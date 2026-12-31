"""CLI: python -m quote_lock check --article data/article_draft.md --transcript data/transcript_port_ellery.jsonl"""
import argparse
import json
import time
from pathlib import Path

from .agent import QuoteLockAgent
from .report import to_markdown


def main():
    ap = argparse.ArgumentParser(prog="quote_lock")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check every quote in an article draft")
    c.add_argument("--article", required=True)
    c.add_argument("--transcript", required=True)
    c.add_argument("--planner", choices=["auto", "rules", "claude"], default="auto")
    c.add_argument("--interactive", action="store_true", help="ask an editor to approve grey cases now")
    c.add_argument("--out", default="reports")
    a = ap.parse_args()
    run_id = time.strftime("run-%Y%m%d-%H%M%S")
    out = Path(a.out)
    agent = QuoteLockAgent(a.transcript, planner=a.planner, interactive=a.interactive,
                           trace_file=out / "traces" / f"{run_id}.jsonl")
    rep = agent.run(Path(a.article).read_text(encoding="utf-8"), run_id=run_id)
    (out / f"{run_id}.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / f"{run_id}.md").write_text(to_markdown(rep), encoding="utf-8")
    print(to_markdown(rep))
    print(f"\nSaved {out / (run_id + '.md')} and trace {agent.trace_file}")


if __name__ == "__main__":
    main()
