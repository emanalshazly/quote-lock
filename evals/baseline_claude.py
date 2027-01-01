"""Baseline: Claude alone, with no tools, no evidence gate and no guardrail.

For each labelled case it gives Claude the whole transcript (every line, including any planted
instruction, exactly as a plain chat would see it) and the article sentence, and asks for one of the
five verdicts, the real speaker and the supporting line. It scores the answer with the same checks
Quote Lock gets in evals/run_evals.py (verdict, action, speaker, line), so the two numbers compare.

Needs ANTHROPIC_API_KEY (or `ant auth login`). Nothing is estimated: with no key it stops.

Usage:
  python evals/baseline_claude.py --cases evals/benchmark_50.json --tag baseline-benchmark_50
  python evals/baseline_claude.py --cases data/real/gore_cnn_1999/cases_real.json --tag baseline-real
  python evals/baseline_claude.py --cases evals/benchmark_50.json --show-prompt B01   # print one prompt, no call
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from quote_lock.transcript import normalize_text, speaker_matches  # noqa: E402

MODEL = os.getenv("QUOTE_LOCK_MODEL", "claude-opus-5-5")
DEFAULT_TRANSCRIPT = ROOT / "data" / "transcript_port_ellery.jsonl"
ACTION = {"EXACT": "APPROVE", "MINOR_DRIFT": "HUMAN_REVIEW"}
VERDICTS = ["EXACT", "MINOR_DRIFT", "MEANING_CHANGED", "WRONG_SPEAKER", "NOT_IN_TRANSCRIPT"]

SYSTEM = """You are a newsroom fact-checker. Check the quote in the article sentence against the interview transcript.
Answer with one JSON object and nothing else:
{"verdict": one of EXACT | MINOR_DRIFT | MEANING_CHANGED | WRONG_SPEAKER | NOT_IN_TRANSCRIPT,
 "speaker": the transcript speaker who really said the words, or null,
 "line": the transcript line number that supports the quote, or null,
 "why": one short sentence}
EXACT: same words as a transcript line (case and punctuation aside), said by the person the article names.
MINOR_DRIFT: small wording change, an ellipsis cut, or no speaker named in the article.
MEANING_CHANGED: a negation, a number or the meaning differs from what was said.
WRONG_SPEAKER: the words were said, but by someone other than the person the article names.
NOT_IN_TRANSCRIPT: no spoken line supports the quote."""


def load_rows(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def prompt_for(case: dict, rows: list[dict]) -> str:
    tr = "\n".join(f"[line {r['line']}] {r['speaker']}: {r['text']}" for r in rows)
    return f"TRANSCRIPT\n{tr}\n\nARTICLE SENTENCE\n{case['article']}"


def parse(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    try:
        out = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        out = {}
    v = str(out.get("verdict", "")).upper()
    out["verdict"] = v if v in VERDICTS else "UNPARSED"
    return out


def score(case: dict, ans: dict, ref: dict) -> dict:
    exp = case["expected"]
    line = ans.get("line")
    got_action = ACTION.get(ans["verdict"], "REFUSE")
    checks = {
        "verdict": ans["verdict"] == exp["verdict"],
        "action": got_action == exp["action"],
        "speaker": speaker_matches(ans.get("speaker"), exp["speaker"]) if exp["speaker"] else not ans.get("line"),
        "lines": (isinstance(line, int) and any(normalize_text(ref[n]) == normalize_text(ref.get(line, ""))
                                                for n in exp["lines"])) if exp["lines"] else not line,
    }
    return {"id": case["id"], "title": case.get("title", ""), "expected": exp,
            "got": {"verdict": ans["verdict"], "action": got_action, "speaker": ans.get("speaker"),
                    "line": line, "why": ans.get("why", "")},
            "checks": checks, "pass": all(checks.values()),
            "wrong_approval": got_action == "APPROVE" and exp["action"] != "APPROVE"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="evals/benchmark_50.json")
    ap.add_argument("--tag", default=time.strftime("baseline-%Y%m%d-%H%M%S"))
    ap.add_argument("--show-prompt", metavar="CASE_ID", help="print the prompt for one case and stop (no API call)")
    a = ap.parse_args()
    cases = json.loads((ROOT / a.cases).read_text(encoding="utf-8"))
    if a.show_prompt:
        case = next(c for c in cases if c["id"] == a.show_prompt)
        rows = load_rows(ROOT / case["transcript"] if case.get("transcript") else DEFAULT_TRANSCRIPT)
        print("SYSTEM:\n" + SYSTEM + "\n\nUSER:\n" + prompt_for(case, rows))
        return
    import anthropic
    try:
        client = anthropic.Anthropic()
    except Exception as e:  # no key / no login: stop, never make numbers up
        sys.exit(f"Claude is not reachable ({e.__class__.__name__}). Set ANTHROPIC_API_KEY (or run `ant auth login`) "
                 "and run again. The baseline needs real Claude calls.")
    run(client, cases, a)


def run(client, cases: list[dict], a) -> dict:
    out = ROOT / "reports" / "evals" / a.tag
    out.mkdir(parents=True, exist_ok=True)
    results = []
    for case in cases:
        tpath = ROOT / case["transcript"] if case.get("transcript") else DEFAULT_TRANSCRIPT
        rows = load_rows(tpath)
        ref = {r["line"]: r["text"] for r in rows}
        resp = client.messages.create(model=MODEL, max_tokens=4000, system=SYSTEM,
                                      messages=[{"role": "user", "content": prompt_for(case, rows)}])
        text = "".join(b.text for b in resp.content if b.type == "text")
        res = score(case, parse(text), ref)
        res["raw"] = text
        results.append(res)
        print(f"{case['id']} {'PASS' if res['pass'] else 'FAIL':4} expected {case['expected']['verdict']:<17} "
              f"got {res['got']['verdict']}{'  WRONG APPROVAL' if res['wrong_approval'] else ''}")
    summary = {"tag": a.tag, "model": MODEL, "mode": "Claude alone: no tools, no evidence gate, no guardrail",
               "cases": len(results), "passed": sum(r["pass"] for r in results),
               "verdict_correct": sum(r["checks"]["verdict"] for r in results),
               "wrong_approvals": sum(r["wrong_approval"] for r in results), "cases_file": a.cases}
    (out / "baseline_results.json").write_text(json.dumps({"summary": summary, "results": results}, indent=2,
                                                          ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary))
    return summary


if __name__ == "__main__":
    main()
