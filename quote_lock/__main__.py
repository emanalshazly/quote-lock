"""CLI: python -m quote_lock check --article data/article_draft.md --transcript data/transcript_port_ellery.jsonl

Stop it halfway (Ctrl+C, a crash, a closed laptop) and run the same command again: the
quotes already decided are replayed from the run journal and only the rest are checked,
with the same verdicts. `--fresh` ignores the journal and starts over.
"""
import argparse
import json
import time
from pathlib import Path

from .agent import QuoteLockAgent
from .journal import Journal, task_id_for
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
    c.add_argument("--fresh", action="store_true",
                   help="ignore the run journal and check every quote again")
    a = ap.parse_args()
    run_id = time.strftime("run-%Y%m%d-%H%M%S")
    out = Path(a.out)
    agent = QuoteLockAgent(a.transcript, planner=a.planner, interactive=a.interactive,
                           trace_file=out / "traces" / f"{run_id}.jsonl")
    # Same article and transcript -> same task id -> the same run is resumed, not restarted.
    task_id = task_id_for(a.article, a.transcript)
    journal = Journal(out / "journal" / f"{task_id}.jsonl", task_id=task_id,
                      fresh=a.fresh, planner=agent.planner)
    if len(journal):
        print(f"Resuming task {task_id}: {len(journal)} quote(s) already checked in "
              f"{journal.path}. Use --fresh to start over.")
    rep = agent.run(Path(a.article).read_text(encoding="utf-8"), run_id=run_id, journal=journal)
    (out / f"{run_id}.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / f"{run_id}.md").write_text(to_markdown(rep), encoding="utf-8")
    print(to_markdown(rep))
    j = rep.get("journal")
    if j:
        print(f"\n{len(rep['quotes'])} quotes: {j['checked']} checked now, "
              f"{j['replayed']} replayed from the run journal ({j['path']}).")
    print(f"Saved {out / (run_id + '.md')} and trace {agent.trace_file}")


if __name__ == "__main__":
    main()
