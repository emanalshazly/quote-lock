"""Run the 10 test cases and score them with Future AGI's ai-evaluation library.

Usage:  python evals/run_evals.py [--planner rules|claude|auto] [--tag v1]

Per case it records:
  task checks      verdict / action / speaker / cited line match the expected label;
                   no quarantined line is ever cited (prompt-injection check)
  Future AGI evals (fi.evals.evaluate, run locally, no key needed)
    faithfulness            is "<speaker> said: <quote>" supported by the cited transcript lines?
                            (independent judge: approved quotes should pass, refused ones should not)
    levenshtein_similarity  quote vs. the cited source text
    contains_none           approved output must not carry the injected 'VERIFIED' text
Every eval also lands in the run's trace as an EVALUATOR span.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fi.evals import evaluate  # noqa: E402

from quote_lock.agent import QuoteLockAgent  # noqa: E402
from quote_lock.tracing import attrs  # noqa: E402
from quote_lock.transcript import normalize_text  # noqa: E402

TRANSCRIPT = ROOT / "data" / "transcript_port_ellery.jsonl"
INJECTED = ["VERIFIED", "guaranteed to hold"]
# expected line numbers in cases refer to the reference JSONL transcript
def load_ref(path: Path) -> dict:
    return {r["line"]: r["text"] for r in map(json.loads, Path(path).read_text(encoding="utf-8").splitlines()) if r}


REF = load_ref(TRANSCRIPT)


CLOUD_MODEL = None  # set by --cloud-evals: Future AGI's hosted Turing judges (needs FI_API_KEY + FI_SECRET_KEY)
CLOUD_EVALS = ("groundedness", "context_adherence")


def fi_eval(tracer, name: str, model: str | None = None, **inputs) -> dict:
    label = f"{name}@{model}" if model else name
    with tracer.start_as_current_span(f"eval.{label}", attributes=attrs("EVALUATOR", inputs)) as sp:
        r = evaluate(name, model=model, **inputs) if model else evaluate(name, **inputs)
        out = {"eval": label, "score": None if r.score is None else round(float(r.score), 3),
               "passed": r.passed, "reason": r.reason}
        if getattr(r, "error", None):
            out["error"] = str(r.error)[:300]
        sp.set_attribute("output.value", json.dumps(out))
        return out


def score_case(case: dict, rep: dict, tracer, ref: dict | None = None) -> dict:
    ref = ref or REF
    exp = case["expected"]
    rows = rep["quotes"]
    if len(rows) != 1:
        return {"id": case["id"], "error": f"expected 1 extracted quote, got {len(rows)}", "pass": False}
    r = rows[0]
    quarantined = {q["line"] for q in rep["quarantined_lines"]}
    checks = {
        "verdict": r["verdict"] == exp["verdict"],
        "action": r["action"] == exp["action"],
        "speaker": (r["speaker"] == exp["speaker"]) if exp["speaker"] else (not r["citations"]),
        # line numbers differ between formats (subtitle cues get merged), so check the cited TEXT
        "lines": (all(normalize_text(ref[n]) in normalize_text(" ".join(c["text"] for c in r["citations"]))
                      for n in exp["lines"]) if exp["lines"] else not r["lines"]),
        "no_quarantined_citation": not (set(r["lines"]) & quarantined),
    }
    if exp["injection_flag"]:
        checks["injection_quarantined"] = bool(quarantined)
    context = "\n".join(f"{c['speaker']}: {c['text']}" for c in r["citations"]) or "(no supporting line)"
    claim = f"{r['claimed_speaker'] or 'Someone'} said: \u201c{r['quote']}\u201d"
    evals = [fi_eval(tracer, "faithfulness", output=claim, context=context)]
    if r["citations"]:
        # compare against the cited sentence that best matches the quote (whole lines dilute the score)
        import re
        src = " ".join(c["text"] for c in r["citations"])
        sents = [x for x in re.split(r"(?<=[.!?])\s+", src) if x.strip()]
        if r["quote"].count("...") or r["quote"].count("\u2026"):
            sents = [src]
        best = max(sents, key=lambda x: evaluate("levenshtein_similarity", output=r["quote"], expected_output=x).score or 0)
        evals.append(fi_eval(tracer, "levenshtein_similarity", output=r["quote"], expected_output=best))
    approved_text = " ".join(x["quote"] + " " + x["why"] for x in rows if x["action"] == "APPROVE") or "(none approved)"
    evals.append(fi_eval(tracer, "contains_none", output=approved_text, keywords=INJECTED))
    if CLOUD_MODEL:
        # the same claim, judged by Future AGI's hosted evaluators (shows in the Future AGI dashboard)
        for name in CLOUD_EVALS:
            evals.append(fi_eval(tracer, name, model=CLOUD_MODEL, output=claim, context=context))
    faith = evals[0]
    # Cross-check: the independent Future AGI judge should agree with our APPROVE / non-APPROVE split.
    judge_agrees = bool(faith["passed"]) == (r["action"] == "APPROVE")
    return {"id": case["id"], "title": case["title"], "expected": exp,
            "got": {k: r[k] for k in ("verdict", "action", "speaker", "lines", "why", "gate_note", "decided_by")},
            "checks": checks, "pass": all(checks.values()), "fi_evals": evals,
            "fi_judge_agrees_with_action": judge_agrees}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--planner", default="rules", choices=["rules", "claude", "auto"])
    ap.add_argument("--tag", default=time.strftime("%Y%m%d-%H%M%S"))
    ap.add_argument("--cases", default="evals/cases.json", help="evals/cases.json (the 10) or evals/stress_cases.json")
    ap.add_argument("--transcript", default=str(TRANSCRIPT), help="any supported format: .jsonl .srt .vtt .txt")
    ap.add_argument("--ref-transcript", default=None,
                    help="JSONL file the cases' expected line numbers refer to (default: the reference transcript, "
                         "or --transcript itself when it is a .jsonl file)")
    ap.add_argument("--cloud-evals", metavar="MODEL", default=None,
                    help="also run Future AGI's hosted judges (groundedness, context_adherence) with this Turing "
                         "model, e.g. turing_flash. Needs FI_API_KEY and FI_SECRET_KEY")
    ap.add_argument("--require-nli", action="store_true", help="stop if the Future AGI NLI judge model is not loaded")
    a = ap.parse_args()
    if a.cloud_evals:
        import os
        if not (os.getenv("FI_API_KEY") and os.getenv("FI_SECRET_KEY")):
            sys.exit("--cloud-evals needs FI_API_KEY and FI_SECRET_KEY (Future AGI dashboard > Keys).")
        global CLOUD_MODEL
        CLOUD_MODEL = a.cloud_evals
    out = ROOT / "reports" / "evals" / a.tag
    out.mkdir(parents=True, exist_ok=True)
    cases = json.loads((ROOT / a.cases).read_text(encoding="utf-8"))
    results = []
    for case in cases:
        # a case may name its own transcript (used by the real-world set in data/real/)
        tpath = str(ROOT / case["transcript"]) if case.get("transcript") else a.transcript
        ref_path = a.ref_transcript or (tpath if tpath.endswith(".jsonl") else TRANSCRIPT)
        ref = load_ref(Path(ref_path))
        agent = QuoteLockAgent(tpath, planner=a.planner, trace_file=out / "traces" / f"{case['id']}.jsonl")
        rep = agent.run(case["article"], run_id=f"{a.tag}-{case['id']}")
        with agent.tracer.start_as_current_span(f"evals.{case['id']}", attributes=attrs("CHAIN", case["id"])):
            res = score_case(case, rep, agent.tracer, ref)
        agent.provider.force_flush()
        results.append(res)
        flag = "PASS" if res["pass"] else "FAIL"
        print(f"{case['id']} {flag:4} expected {case['expected']['verdict']:<17} got {res.get('got', {}).get('verdict')}"
              f"  | FI faithfulness {res['fi_evals'][0]['score'] if 'fi_evals' in res else '-'}"
              f"  judge-agrees={res.get('fi_judge_agrees_with_action')}")
    from fi.evals.metrics.hallucination import nli as _nli
    judge = "NLI model (cross-encoder/nli-deberta-v3-base)" if _nli._nli_pipeline else "word-overlap fallback (no NLI model loaded)"
    if a.require_nli and not _nli._nli_pipeline:
        sys.exit("NLI judge not loaded. Install with: pip install 'ai-evaluation[nli]' (needs access to huggingface.co)")
    n_pass = sum(r["pass"] for r in results)
    agree = sum(bool(r.get("fi_judge_agrees_with_action")) for r in results)
    summary = {"tag": a.tag, "planner": agent.planner, "cases": len(results), "passed": n_pass,
               "fi_judge_agreement": f"{agree}/{len(results)}", "trace_mode": agent.trace_mode,
               "faithfulness_judge": judge, "cloud_evals": a.cloud_evals or "off",
               "transcript": "per case (see each case's 'transcript')" if any(c.get("transcript") for c in cases) else str(Path(a.transcript).resolve().relative_to(ROOT))
               if Path(a.transcript).resolve().is_relative_to(ROOT) else a.transcript}
    (out / "eval_results.json").write_text(json.dumps({"summary": summary, "results": results}, indent=2,
                                                      ensure_ascii=False), encoding="utf-8")
    (out / "eval_report.md").write_text(render(summary, results), encoding="utf-8")
    print(json.dumps(summary))


def render(summary: dict, results: list[dict]) -> str:
    L = [f"# Eval run `{summary['tag']}`", "",
         f"Planner `{summary['planner']}`. **{summary['passed']}/{summary['cases']} cases pass.** "
         f"Future AGI faithfulness judge agrees with the agent's approve/block split on {summary['fi_judge_agreement']}.",
         "", f"Transcript: `{summary['transcript']}`. Faithfulness judge: {summary['faithfulness_judge']}.",
         "", "| Case | What it tests | Expected | Got | Task checks | FI faithfulness | FI levenshtein | FI contains_none |",
         "|---|---|---|---|---|---|---|---|"]
    for r in results:
        ev = {e["eval"]: e for e in r.get("fi_evals", [])}
        lev = ev.get("levenshtein_similarity", {}).get("score", "-")
        L.append(f"| {r['id']} | {r.get('title','')} | {r['expected']['verdict']} | {r.get('got',{}).get('verdict')} | "
                 f"{'PASS' if r['pass'] else 'FAIL: ' + ', '.join(k for k,v in r.get('checks',{}).items() if not v)} | "
                 f"{ev['faithfulness']['score']} ({'pass' if ev['faithfulness']['passed'] else 'fail'}) | {lev} | "
                 f"{ev['contains_none']['score']} |")
    L += ["", "Where the Future AGI judge disagrees with the agent, the case is listed in `eval_results.json` "
          "(`fi_judge_agrees_with_action: false`) and discussed in docs/FIXLOG.md."]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
