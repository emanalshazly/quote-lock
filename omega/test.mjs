// node --test test.mjs   (needs the Python requirements installed; set QUOTE_LOCK_PYTHON to your venv's python)
// A run killed halfway resumes from the Omega journal and ends with the same verdicts as a full run.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readFileSync, rmSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "..");
const EXPECTED = ["EXACT", "EXACT", "MINOR_DRIFT", "MINOR_DRIFT", "MEANING_CHANGED", "MEANING_CHANGED",
  "WRONG_SPEAKER", "NOT_IN_TRANSCRIPT", "NOT_IN_TRANSCRIPT", "NOT_IN_TRANSCRIPT"];

function run(task, extra = []) {
  return spawnSync(process.execPath, [join(HERE, "run.mjs"), "--article", join(REPO, "data/article_draft.md"),
    "--transcript", join(REPO, "data/transcript_port_ellery.jsonl"), "--task", task, "--planner", "rules", ...extra],
  { encoding: "utf8", env: { ...process.env, ANTHROPIC_API_KEY: "" } });
}

test("a run killed after 3 quotes resumes and finishes with the full-run verdicts", () => {
  const task = `test-resume-${process.pid}`;
  const first = run(task, ["--crash-after", "3"]);
  assert.equal(first.signal, "SIGKILL", first.stderr);
  assert.match(first.stdout, /process killed while checking Q4/);

  const second = run(task);
  assert.equal(second.status, 0, second.stderr);
  assert.match(second.stdout, /Resuming task .*: 3 of 10 quotes already checked/);
  assert.match(second.stdout, /7 checked now, 3 replayed from the Omega journal/);

  const report = JSON.parse(readFileSync(join(REPO, "reports/omega", task, "report.json"), "utf8"));
  assert.deepEqual(report.quotes.map((q) => q.verdict), EXPECTED);
  assert.deepEqual(report.summary, { APPROVE: 2, HUMAN_REVIEW: 2, REFUSE: 6 });
  assert.equal(report.quarantined_lines.length, 1);

  const third = run(task);
  assert.match(third.stdout, /already finished: replaying 10 journaled results/);
  rmSync(join(REPO, "reports/omega", task), { recursive: true, force: true });
});
