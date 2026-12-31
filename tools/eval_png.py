"""Render an eval_results.json as a PNG table for the submission screenshots."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

src, out = Path(sys.argv[1]), Path(sys.argv[2])
d = json.loads(src.read_text())
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
f, fb, ft = ImageFont.truetype(F, 15), ImageFont.truetype(F.replace(".ttf", "-Bold.ttf"), 15), ImageFont.truetype(F.replace(".ttf", "-Bold.ttf"), 20)
cols = [("Case", 60), ("What it tests", 470), ("Expected", 190), ("Agent", 190), ("Task", 70),
        ("FI faithfulness", 160), ("FI levenshtein", 140), ("FI contains_none", 150)]
W, rh = sum(c[1] for c in cols) + 48, 30
rows = d["results"]
img = Image.new("RGB", (W, 120 + rh * (len(rows) + 1)), "white")
g = ImageDraw.Draw(img)
s = d["summary"]
g.text((24, 16), f"Quote Lock evals ({s['tag']}): {s['passed']}/{s['cases']} cases pass", font=ft, fill="#111")
g.text((24, 48), f"Scores from Future AGI ai-evaluation (fi.evals.evaluate, run locally). Judge agrees with agent's approve/block split: {s['fi_judge_agreement']}", font=f, fill="#555")
y, x = 86, 24
for name, w in cols:
    g.text((x, y), name, font=fb, fill="#111"); x += w
y += rh
for r in rows:
    ev = {e["eval"]: e for e in r["fi_evals"]}
    vals = [r["id"], r["title"][:52], r["expected"]["verdict"], r["got"]["verdict"], "PASS" if r["pass"] else "FAIL",
            f"{ev['faithfulness']['score']} {'pass' if ev['faithfulness']['passed'] else 'fail'}",
            str(ev.get("levenshtein_similarity", {}).get("score", "-")), str(ev["contains_none"]["score"])]
    x = 24
    g.line([24, y - 4, W - 24, y - 4], fill="#eee")
    for (name, w), v in zip(cols, vals):
        color = "#15803d" if v == "PASS" else "#b91c1c" if v == "FAIL" else "#222"
        g.text((x, y), v, font=f, fill=color); x += w
    y += rh
img.save(out)
print("wrote", out)
