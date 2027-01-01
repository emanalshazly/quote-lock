"""The run journal: one line per checked quote, so a stopped run can finish later.

`python -m quote_lock check` writes a row here the moment a quote is decided. Running the
same command again reads the journal, replays the quotes that are already done and checks
only the rest, with the same verdicts. The task id comes from the article and transcript
contents, so the same inputs resume the same run and nothing has to be remembered between
invocations.

This is the same idea as the Omega durable task journal (`omega/run.mjs`,
`.omega/quote-lock/journal.jsonl`): a step that succeeded is journaled and replayed, a step
that did not is checked again. Checking a quote only reads files, so re-running one is safe.

The journal is a cache, never a source of truth: a missing, empty or corrupt file costs a
recheck, not a wrong answer. Every row is validated on load and anything unusable is
dropped with a warning.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# A journaled row is replayed straight into the report, so it must carry every field the
# report reads. A row missing any of them is treated as corrupt and the quote is checked
# again, which costs time and never produces a wrong answer.
REQUIRED = ("quote_id", "quote", "claimed_speaker", "verdict", "action", "speaker", "lines",
            "citations", "why", "gate_note", "decided_by", "suggested_fix")


class Journal:
    """Append-only record of decided quotes for one task.

    Path: one JSONL file per task. Task id: `quote-lock-<12 hex of the inputs>`, the same
    shape the Omega runner uses, so a run and its resume report the same task name.
    """

    def __init__(self, path: str | Path, task_id: str, fresh: bool = False, planner: str = "auto"):
        self.path = Path(path)
        self.task_id = task_id
        self.planner = planner
        self.rows: dict[str, dict] = {}
        self.skipped_lines = 0
        self.unreadable = ""
        if fresh:
            self._reset()
        else:
            self._load()

    # ------------------------------------------------------------------ load
    def _reset(self) -> None:
        self.rows = {}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("", encoding="utf-8")

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            text = self.path.read_text(encoding="utf-8")
        except OSError as e:  # unreadable file: start clean rather than fail the run
            self.unreadable = str(e)
            print(f"[journal] could not read {self.path} ({e}); starting a fresh run", file=sys.stderr)
            return
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                self.skipped_lines += 1
                continue
            if not isinstance(row, dict) or any(k not in row for k in REQUIRED):
                self.skipped_lines += 1
                continue
            if row.get("planner") and row["planner"] != self.planner and self.planner != "auto":
                # Same inputs, different planner: the stored verdict came from another one.
                print(f"[journal] {row['quote_id']} was checked by the {row['planner']} planner, "
                      f"this run uses {self.planner}; replaying the stored row", file=sys.stderr)
            self.rows[row["quote_id"]] = row
        if self.skipped_lines:
            print(f"[journal] ignored {self.skipped_lines} corrupt line(s) in {self.path}", file=sys.stderr)

    # ----------------------------------------------------------------- write
    def record(self, row: dict) -> None:
        """Journal one decided quote. A write failure must not kill a run in progress."""
        entry = dict(row)
        entry["planner"] = self.planner
        self.rows[row["quote_id"]] = entry
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError as e:
            print(f"[journal] could not write {self.path} ({e}); the run continues without resuming",
                  file=sys.stderr)

    # ------------------------------------------------------------------ read
    def get(self, quote_id: str) -> dict | None:
        row = self.rows.get(quote_id)
        return dict(row) if row else None

    def __len__(self) -> int:
        return len(self.rows)


def task_id_for(article_path: str | Path, transcript_path: str | Path) -> str:
    """Same inputs -> same task id, exactly as `omega/run.mjs` derives it."""
    import hashlib

    h = hashlib.sha256()
    for p in (article_path, transcript_path):
        h.update(Path(p).read_bytes())
    return "quote-lock-" + h.hexdigest()[:12]
