#!/usr/bin/env node
// Quote Lock as an Omega durable task: one journaled step per quote, so a run that is stopped
// halfway (Ctrl+C, a crash, a closed laptop) picks up where it left off when you run it again.
//
//   cd omega && npm install
//   node run.mjs --article ../data/article_draft.md --transcript ../data/transcript_port_ellery.jsonl
//
// Each quote is checked by the Python agent (quote_lock/omega_bridge.py), with the same tools, evidence
// gate, Future AGI guardrail and traceAI spans as `python -m quote_lock check`. Omega's journal
// (FileOmegaDurableTaskJournalStore) records every step before and after it runs; a re-run replays the
// checked quotes from the journal and only checks the rest.
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import {
  FileOmegaDurableTaskJournalStore,
  planOmegaDurableTaskRecovery,
  runOmegaDurableTaskEpoch
} from "@future-agi/omega-core";

const REPO = resolve(dirname(fileURLToPath(import.meta.url)), "..");

function parseArgs(argv) {
  const a = { planner: "auto", python: process.env.QUOTE_LOCK_PYTHON || "python3" };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    const v = () => argv[++i];
    if (k === "--article") a.article = resolve(v());
    else if (k === "--transcript") a.transcript = resolve(v());
    else if (k === "--task") a.task = v();
    else if (k === "--planner") a.planner = v();
    else if (k === "--python") a.python = v();
    else if (k === "--crash-after") a.crashAfter = Number(v()); // demo: kill this process after N quotes
    else if (k === "--fresh") a.fresh = true;
    else if (k === "-h" || k === "--help") a.help = true;
  }
  return a;
}

function bridge(args, python) {
  return new Promise((ok, fail) => {
    const p = spawn(python, ["-m", "quote_lock.omega_bridge", ...args], { cwd: REPO, stdio: ["ignore", "pipe", "pipe"] });
    let out = "";
    let err = "";
    p.stdout.on("data", (d) => (out += d));
    p.stderr.on("data", (d) => (err += d));
    p.on("error", fail);
    p.on("close", (code) => {
      if (code !== 0) return fail(new Error(`bridge ${args[0]} exited ${code}: ${err.trim().split("\n").slice(-3).join(" | ")}`));
      try { ok(JSON.parse(out.trim().split("\n").pop())); } catch (e) { fail(new Error(`bridge ${args[0]} sent no JSON: ${e.message}`)); }
    });
  });
}

const LABEL = { APPROVE: "APPROVED", HUMAN_REVIEW: "EDITOR", REFUSE: "BLOCKED" };

async function main() {
  const a = parseArgs(process.argv.slice(2));
  if (a.help || !a.article || !a.transcript) {
    console.log("usage: node run.mjs --article FILE --transcript FILE [--task ID] [--planner auto|rules|claude] [--fresh] [--crash-after N]");
    process.exit(a.help ? 0 : 2);
  }
  // Same inputs -> same task id, so running the same command again resumes the same run.
  const digest = createHash("sha256").update(readFileSync(a.article)).update(readFileSync(a.transcript)).digest("hex").slice(0, 12);
  const taskId = a.task || `quote-lock-${digest}`;
  const epochId = a.fresh ? `e-${Date.now()}` : "e1";
  const runDir = join(REPO, "reports", "omega", taskId);
  mkdirSync(join(runDir, "traces"), { recursive: true });
  const journal = new FileOmegaDurableTaskJournalStore(join(REPO, ".omega", "quote-lock", "journal.jsonl"));
  const common = ["--article", a.article, "--transcript", a.transcript, "--planner", a.planner];

  // The quote list is pure (same article -> same quotes), so it is read fresh on every start.
  const plan = await bridge([...common, "extract", "--trace-file", join(runDir, "traces", "extract.jsonl")], a.python);
  const stepIds = plan.quotes.map((q) => `check-${q.quote_id}`);

  const recovery = await planOmegaDurableTaskRecovery({ taskId, epochId, journal, expectedStepIds: stepIds, staleAfterMs: 0 });
  const done = recovery.completedStepIds.length;
  if (done > 0 && done < stepIds.length) {
    console.log(`Resuming task ${taskId}: ${done} of ${stepIds.length} quotes already checked, next ${recovery.nextStepId ?? recovery.pendingStepIds[0]}.`);
  } else if (done === stepIds.length) {
    console.log(`Task ${taskId} already finished: replaying ${done} journaled results.`);
  } else {
    console.log(`Starting task ${taskId}: ${stepIds.length} quotes, planner ${plan.planner}, ${plan.transcript_format} transcript.`);
  }
  for (const q of plan.quarantined_lines) {
    console.log(`  Guardrail: transcript line ${q.line} quarantined (${q.reason}); it can't be used as evidence.`);
  }

  let ranThisTime = 0;
  const steps = plan.quotes.map((q) => ({
    stepId: `check-${q.quote_id}`,
    // An activity is journaled and replayed once it succeeded, so a checked quote is never checked twice.
    stepKind: "activity",
    input: { quote_id: q.quote_id, quote: q.quote, claimed_speaker: q.claimed_speaker },
    handler: async () => {
      if (a.crashAfter !== undefined && ranThisTime >= a.crashAfter) {
        console.log(`  (demo) process killed while checking ${q.quote_id}`);
        process.kill(process.pid, "SIGKILL");
      }
      const row = await bridge([...common, "check", "--quote-id", q.quote_id,
        "--trace-file", join(runDir, "traces", `${q.quote_id}.jsonl`)], a.python);
      ranThisTime++;
      console.log(`  ${q.quote_id}  ${LABEL[row.action].padEnd(8)} ${row.verdict.padEnd(18)} ${row.citations[0] ? `line ${row.citations[0].line} [${row.citations[0].t}] ${row.citations[0].speaker}` : "no supporting line"}`);
      return { result: row };
    }
  }));

  // Checks only read files, so a step left "started" by a killed process is safe to run again.
  const receipt = await runOmegaDurableTaskEpoch({
    taskId, epochId, journal, steps,
    takeOverStepIds: recovery.unsafeStartedStepIds,
    metadata: { article: a.article, transcript: a.transcript }
  });
  const rows = receipt.steps.map((s) => s.result).filter(Boolean);
  const replayed = receipt.steps.filter((s) => s.replayed).length;
  const summary = { APPROVE: 0, HUMAN_REVIEW: 0, REFUSE: 0 };
  for (const r of rows) summary[r.action]++;
  const report = {
    task_id: taskId, epoch_id: epochId, status: receipt.status, planner: plan.planner,
    transcript_format: plan.transcript_format, speaker_labels: plan.speaker_labels,
    quarantined_lines: plan.quarantined_lines, quotes: rows, summary,
    steps: receipt.steps.map((s) => ({ step: s.stepId, status: s.status, replayed: s.replayed }))
  };
  writeFileSync(join(runDir, "report.json"), JSON.stringify(report, null, 2));
  console.log(`\n${receipt.status}: ${summary.APPROVE} approved, ${summary.HUMAN_REVIEW} need an editor, ${summary.REFUSE} blocked` +
    ` (${ranThisTime} checked now, ${replayed} replayed from the Omega journal).`);
  console.log(`Report: ${join("reports", "omega", taskId, "report.json")}`);
  if (receipt.status !== "succeeded") process.exitCode = 1;
}

main().catch((e) => { console.error(e.message); process.exit(1); });
