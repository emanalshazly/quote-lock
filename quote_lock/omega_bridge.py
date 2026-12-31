"""Bridge for the Omega durable runner (omega/run.mjs): one JSON answer per call.

  python -m quote_lock.omega_bridge extract --article A --transcript T
      -> {"quotes": [...], "quarantined_lines": [...], "transcript_format": ..., "speaker_labels": ...}
  python -m quote_lock.omega_bridge check --article A --transcript T --quote-id Q3 --trace-file F
      -> one report row for that quote (grey cases are queued for an editor, never approved here)

Each call loads and screens the transcript again, so a step that runs after a crash or a restart
sees exactly what the first run saw. The JSON goes to stdout; everything else goes to stderr.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import sys
from pathlib import Path

from .agent import QuoteLockAgent
from .importers import load_any
from .transcript import screen_transcript


def _load(transcript: str):
    tr = load_any(transcript)
    qlog = screen_transcript(tr)
    return tr, qlog


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="quote_lock.omega_bridge")
    ap.add_argument("cmd", choices=["extract", "check"])
    ap.add_argument("--article", required=True)
    ap.add_argument("--transcript", required=True)
    ap.add_argument("--quote-id")
    ap.add_argument("--planner", choices=["auto", "rules", "claude"], default="auto")
    ap.add_argument("--trace-file", default="reports/omega/traces/bridge.jsonl")
    a = ap.parse_args(argv)

    article = Path(a.article).read_text(encoding="utf-8")
    out = sys.stdout
    with contextlib.redirect_stdout(sys.stderr):  # keep stdout for the one JSON answer
        agent = QuoteLockAgent(a.transcript, planner=a.planner, trace_file=a.trace_file)
        tr, qlog = _load(a.transcript)
        quotes = agent._tool("extract_quotes", {"article": article}, None, tr)
        if a.cmd == "extract":
            answer = {"quotes": quotes, "quarantined_lines": qlog, "planner": agent.planner,
                      "transcript_format": getattr(tr, "format", "jsonl"),
                      "speaker_labels": getattr(tr, "labeled", True)}
        else:
            q = next((q for q in quotes if q["quote_id"] == a.quote_id), None)
            if q is None:
                print(json.dumps({"error": f"no quote {a.quote_id} in the article"}), file=out)
                return 2
            answer = agent.check_quote(q, tr)
        agent.provider.force_flush()
    print(json.dumps(answer, ensure_ascii=False), file=out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
