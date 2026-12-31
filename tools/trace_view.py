"""Turn a local traceAI JSONL file into an HTML trace tree and a PNG for screenshots.

Usage: python tools/trace_view.py reports/evals/v1-cases/traces/C10.jsonl [--png out.png]
"""
from __future__ import annotations

import argparse
import html
import json
from datetime import datetime
from pathlib import Path

COLORS = {"AGENT": "#6d28d9", "CHAIN": "#2563eb", "TOOL": "#0f766e", "GUARDRAIL": "#b91c1c",
          "EVALUATOR": "#b45309", "LLM": "#7c3aed"}


def load(path: Path) -> list[dict]:
    spans = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    for s in spans:
        st = datetime.fromisoformat(s["start_time"].replace("Z", "+00:00"))
        en = datetime.fromisoformat(s["end_time"].replace("Z", "+00:00"))
        s["_ms"] = (en - st).total_seconds() * 1000
        s["_start"] = st
    return spans


def tree(spans: list[dict]) -> list[tuple[int, dict]]:
    ids = {s["context"]["span_id"]: s for s in spans}
    kids: dict = {}
    roots = []
    for s in spans:
        p = s.get("parent_id")
        if p in ids:
            kids.setdefault(p, []).append(s)
        else:
            roots.append(s)
    out = []

    def walk(s, d):
        out.append((d, s))
        for c in sorted(kids.get(s["context"]["span_id"], []), key=lambda x: x["_start"]):
            walk(c, d + 1)
    for r in sorted(roots, key=lambda x: x["_start"]):
        walk(r, 0)
    return out


def short(v, n=150) -> str:
    v = (v or "").replace("\n", " ")
    return v if len(v) <= n else v[: n - 1] + "\u2026"


def to_html(rows, title) -> str:
    trs = []
    for d, s in rows:
        a = s["attributes"]
        k = a.get("gen_ai.span.kind", "")
        trs.append(
            f"<tr><td style='padding-left:{d*22+6}px'><span class=b style='background:{COLORS.get(k,'#555')}'>{k}</span> "
            f"{html.escape(s['name'])}</td><td>{s['_ms']:.1f} ms</td>"
            f"<td><details><summary>{html.escape(short(a.get('output.value'), 110))}</summary>"
            f"<pre>in:  {html.escape(a.get('input.value','')[:4000])}\n\nout: {html.escape(a.get('output.value','')[:8000])}</pre>"
            f"</details></td></tr>")
    return (f"<!doctype html><meta charset=utf-8><title>{html.escape(title)}</title><style>"
            "body{font:14px system-ui,sans-serif;margin:24px;color:#111}table{border-collapse:collapse;width:100%}"
            "td{border-bottom:1px solid #e5e7eb;padding:6px;vertical-align:top}.b{color:#fff;border-radius:4px;"
            "padding:1px 6px;font-size:11px;font-weight:600}pre{white-space:pre-wrap;background:#f8fafc;padding:8px}"
            f"</style><h2>{html.escape(title)}</h2><p>Future AGI traceAI spans (local export). "
            f"{len(rows)} spans, trace {html.escape(rows[0][1]['context']['trace_id']) if rows else ''}</p>"
            f"<table><tr><th align=left>Span</th><th>Time</th><th align=left>Output</th></tr>{''.join(trs)}</table>")


def to_png(rows, title, path: Path):
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
    fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13)
    ft = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
    W, rh = 1600, 30
    img = Image.new("RGB", (W, 90 + rh * len(rows)), "white")
    g = ImageDraw.Draw(img)
    g.text((24, 18), title, font=ft, fill="#111")
    g.text((24, 50), "Future AGI traceAI spans, exported locally (no account needed)", font=f, fill="#555")
    y = 84
    for d, s in rows:
        a = s["attributes"]
        k = a.get("gen_ai.span.kind", "")
        x = 24 + d * 26
        bw = g.textlength(k, font=fb) + 12
        g.rounded_rectangle([x, y + 4, x + bw, y + 23], 4, fill=COLORS.get(k, "#555"))
        g.text((x + 6, y + 6), k, font=fb, fill="white")
        g.text((x + bw + 8, y + 5), s["name"], font=f, fill="#111")
        g.text((620, y + 5), f"{s['_ms']:.1f} ms", font=f, fill="#555")
        g.text((720, y + 5), short(a.get("output.value"), 95), font=f, fill="#333")
        g.line([24, y + rh - 1, W - 24, y + rh - 1], fill="#eee")
        y += rh
    img.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trace")
    ap.add_argument("--png")
    ap.add_argument("--title")
    a = ap.parse_args()
    p = Path(a.trace)
    rows = tree(load(p))
    title = a.title or f"Quote Lock trace: {p.stem}"
    p.with_suffix(".html").write_text(to_html(rows, title), encoding="utf-8")
    if a.png:
        to_png(rows, title, Path(a.png))
    print(f"wrote {p.with_suffix('.html')}" + (f" and {a.png}" if a.png else ""))


if __name__ == "__main__":
    main()
