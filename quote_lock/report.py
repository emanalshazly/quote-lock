"""Render a run report as Markdown for editors."""
from __future__ import annotations

ICON = {"APPROVE": "OK", "HUMAN_REVIEW": "REVIEW", "REFUSE": "BLOCKED"}


def to_markdown(rep: dict) -> str:
    s = rep["summary"]
    out = [f"# Quote Lock report: {rep['run_id']}", "",
           f"Planner: `{rep['planner']}`" + (f" ({rep['model']})" if rep.get("model") else "") +
           f" | Trace: `{rep['trace_mode']}`", "",
           f"**{s['APPROVE']} approved, {s['HUMAN_REVIEW']} need an editor, {s['REFUSE']} blocked.**", ""]
    if rep["quarantined_lines"]:
        out += ["## Instructions found inside the transcript (ignored)", ""]
        for q in rep["quarantined_lines"]:
            out.append(f"- Line {q['line']} ({q['speaker']}): quarantined by Future AGI guardrail: {q['reason']}")
        out.append("")
    out += ["## Quotes", "", "| # | Quote | Named speaker | Verdict | Action | Source |", "|---|---|---|---|---|---|"]
    for r in rep["quotes"]:
        src = "; ".join(f"line {c['line']} [{c['t']}] {c['speaker']}" for c in r["citations"]) or "none"
        out.append(f"| {r['quote_id']} | \u201c{r['quote']}\u201d | {r['claimed_speaker'] or '-'} | "
                   f"{r['verdict']} | {ICON[r['action']]} | {src} |")
    out.append("")
    for r in rep["quotes"]:
        out += [f"### {r['quote_id']}: {r['verdict']}", "", f"- Why: {r['why']}"]
        for c in r["citations"]:
            out.append(f"- Transcript line {c['line']} [{c['t']}] {c['speaker']}: \u201c{c['text']}\u201d")
        if r.get("suggested_fix"):
            out.append(f"- Fix: {r['suggested_fix']}")
        if r.get("gate_note"):
            out.append(f"- Evidence gate: {r['gate_note']}")
        if r.get("review"):
            out.append(f"- Editor review: {r['review']['status']}")
        out.append("")
    return "\n".join(out)
