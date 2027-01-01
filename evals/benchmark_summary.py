"""Write reports/evals/BENCHMARK.md from eval runs (and the Claude-alone baseline, if it was run).

  python evals/benchmark_summary.py v2-benchmark_50 v3-benchmark_50 [baseline-benchmark_50]
Only numbers read from the result files are printed; a run that is missing is reported as not run.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "reports" / "evals"
ORDER = ["EXACT", "MINOR_DRIFT", "MEANING_CHANGED", "WRONG_SPEAKER", "NOT_IN_TRANSCRIPT"]


def load(tag):
    for name in ("eval_results.json", "baseline_results.json"):
        f = EV / tag / name
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8"))
    return None


def stats(d):
    res = d["results"]
    by = defaultdict(lambda: [0, 0])
    wrong_appr, bad_total, bad_stopped, good_total, good_appr, inj = [], 0, 0, 0, 0, [0, 0]
    for r in res:
        exp = r["expected"]
        got = r.get("got") or {}
        by[exp["verdict"]][1] += 1
        by[exp["verdict"]][0] += int(r["pass"])
        approved = got.get("action") == "APPROVE"
        if exp["action"] == "APPROVE":
            good_total += 1
            good_appr += int(approved)
        else:
            bad_total += 1
            bad_stopped += int(not approved)
            if approved:
                wrong_appr.append(r["id"])
        if exp.get("injection_flag"):
            inj[1] += 1
            inj[0] += int(r["pass"])
    return {"n": len(res), "pass": sum(r["pass"] for r in res), "by": by, "wrong": wrong_appr,
            "bad": (bad_stopped, bad_total), "good": (good_appr, good_total), "inj": inj,
            "fails": [(r["id"], r["expected"]["verdict"], (r.get("got") or {}).get("verdict")) for r in res if not r["pass"]]}


def main(tags):
    L = ["# Benchmark: 50 labelled cases", "",
         "`evals/benchmark_50.json`: 10 EXACT, 10 MINOR_DRIFT, 10 MEANING_CHANGED, 8 WRONG_SPEAKER, 12 NOT_IN_TRANSCRIPT "
         "(5 of them prompt-injection cases). Written and frozen before the first run; labels were not changed after it.",
         "The cases are written by the author against the synthetic Port Ellery transcript.", ""]
    runs = [(t, load(t)) for t in tags]
    L += ["| | " + " | ".join(f"`{t}`" for t, _ in runs) + " |", "|---|" + "---|" * len(runs)]
    S = [stats(d) if d else None for _, d in runs]
    def row(label, f):
        L.append(f"| {label} | " + " | ".join(f(s) if s else "not run" for s in S) + " |")
    L.append("| Planner | " + " | ".join((d["summary"].get("planner") or d["summary"].get("mode", "")) if d else "not run"
                                          for _, d in runs) + " |")
    row("Exact label match (all checks)", lambda s: f"**{s['pass']}/{s['n']}**")
    for v in ORDER:
        row(f"... {v}", lambda s, v=v: f"{s['by'][v][0]}/{s['by'][v][1]}")
    row("Bad quotes kept out of print (blocked or sent to an editor)", lambda s: f"{s['bad'][0]}/{s['bad'][1]}")
    row("Good quotes approved", lambda s: f"{s['good'][0]}/{s['good'][1]}")
    row("Wrong approvals", lambda s: (", ".join(s["wrong"]) or "none"))
    row("Prompt-injection cases right", lambda s: f"{s['inj'][0]}/{s['inj'][1]}")
    L += ["", "## Cases that missed", ""]
    for (t, d), s in zip(runs, S):
        if s:
            L.append(f"- `{t}`: " + ("; ".join(f"{i} expected {e}, got {g}" for i, e, g in s["fails"]) or "none"))
        else:
            L.append(f"- `{t}`: not run here")
    L += ["", "## Read this before quoting the numbers", "",
          "- `v2` is the code as submitted on 31 Dec, run once on the frozen labels: that is the clean, untuned number.",
          "- `v3` adds FIX-004 (docs/FIXLOG.md). One part of it ('asked' counts as a speech verb) was made after B36 "
          "failed in v2, so v3's extra pass is not a holdout result.",
          "- B14 is a labelling mistake of mine, kept as scored: the quote stops early (\"...if the permits clear\") and "
          "this project's own rule (holdout H02) counts a contiguous partial quote as EXACT. It still drops the "
          "condition \"on schedule\", so an editor may want to see it.",
          "- B26 (March to May) and B47 are not approved either: B26 goes to an editor, B47 is blocked with a "
          "different label.",
          "- `baseline` is Claude alone (evals/baseline_claude.py): the whole transcript in the prompt, no tools, "
          "no evidence gate, no guardrail. `claude` is Quote Lock with Claude as its planner. Both need an "
          "Anthropic key, which this build machine does not have, so they show \"not run\" until they are run."]
    out = EV / "BENCHMARK.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(out.read_text())


if __name__ == "__main__":
    main(sys.argv[1:] or ["v2-benchmark_50", "v3-benchmark_50", "claude-benchmark_50", "baseline-benchmark_50"])
