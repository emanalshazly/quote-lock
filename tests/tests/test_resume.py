"""The run journal: a stopped `check` finishes where it left off, with the same verdicts."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from quote_lock.agent import QuoteLockAgent
from quote_lock.journal import Journal, task_id_for

ROOT = Path(__file__).resolve().parents[1]
ARTICLE = ROOT / "data" / "article_draft.md"
TRANSCRIPT = ROOT / "data" / "transcript_port_ellery.jsonl"


def _agent(tmp_path, name="trace.jsonl"):
    return QuoteLockAgent(TRANSCRIPT, planner="rules", trace_file=tmp_path / name)


def test_resume_after_interruption_gives_the_same_verdicts(tmp_path):
    article = ARTICLE.read_text(encoding="utf-8")
    # 1. one uninterrupted run, no journal: the reference verdicts
    reference = _agent(tmp_path, "full.jsonl").run(article)

    # 2. a run that dies after 3 quotes, as a killed process would
    journal_path = tmp_path / "journal.jsonl"
    journal = Journal(journal_path, "task-1", planner="rules")
    dying = _agent(tmp_path, "dying.jsonl")
    real_check, seen = dying.check_quote, {"n": 0}

    def flaky(q, tr):
        if seen["n"] >= 3:
            raise KeyboardInterrupt  # the process is stopped here
        seen["n"] += 1
        return real_check(q, tr)

    dying.check_quote = flaky
    with pytest.raises(KeyboardInterrupt):
        dying.run(article, journal=journal)
    assert len(journal) == 3, "only the decided quotes are journaled"

    # 3. the same command again: the 3 are replayed, the rest are checked
    resumed = _agent(tmp_path, "resumed.jsonl").run(
        article, journal=Journal(journal_path, "task-1", planner="rules"))
    assert resumed["journal"]["replayed"] == 3
    assert resumed["journal"]["checked"] == len(reference["quotes"]) - 3
    assert [(r["quote_id"], r["verdict"], r["action"]) for r in resumed["quotes"]] == \
           [(r["quote_id"], r["verdict"], r["action"]) for r in reference["quotes"]]
    assert resumed["summary"] == reference["summary"]


def test_a_third_run_replays_everything(tmp_path):
    article = ARTICLE.read_text(encoding="utf-8")
    path = tmp_path / "j.jsonl"
    first = _agent(tmp_path, "a.jsonl").run(article, journal=Journal(path, "t", planner="rules"))
    again = _agent(tmp_path, "b.jsonl").run(article, journal=Journal(path, "t", planner="rules"))
    assert again["journal"]["replayed"] == len(first["quotes"])
    assert again["journal"]["checked"] == 0
    assert [r["verdict"] for r in again["quotes"]] == [r["verdict"] for r in first["quotes"]]


def test_corrupt_journal_costs_a_recheck_not_a_wrong_answer(tmp_path):
    path = tmp_path / "j.jsonl"
    good = {"quote_id": "Q1", "quote": "x", "claimed_speaker": None, "verdict": "EXACT",
            "action": "APPROVE", "speaker": "Voss", "lines": [7], "citations": [], "why": "",
            "gate_note": "", "decided_by": "evidence", "suggested_fix": None}
    path.write_text(json.dumps(good) + "\n"
                    "this is not json\n"
                    '{"quote_id": "Q2", "verdict": "EXACT", "action": "APPROVE"}\n'
                    '{"no_quote_id": true}\n', encoding="utf-8")
    journal = Journal(path, "t", planner="rules")
    # the two junk lines AND the partial row are dropped: a partial row would break the report
    assert len(journal) == 1 and journal.skipped_lines == 3
    assert journal.get("Q1")["verdict"] == "EXACT"
    assert journal.get("Q2") is None


def test_a_partial_journal_row_is_rechecked_not_replayed(tmp_path):
    article = ARTICLE.read_text(encoding="utf-8")
    path = tmp_path / "j.jsonl"
    reference = _agent(tmp_path, "ref.jsonl").run(article)
    # Q1 as a partial row (the shape an older or hand-edited journal could leave)
    path.write_text('{"quote_id": "Q1", "verdict": "EXACT", "action": "APPROVE"}\n', encoding="utf-8")
    rep = _agent(tmp_path, "r.jsonl").run(article, journal=Journal(path, "t", planner="rules"))
    assert rep["journal"]["replayed"] == 0, "a partial row must not be replayed"
    assert [r["verdict"] for r in rep["quotes"]] == [r["verdict"] for r in reference["quotes"]]


def test_missing_journal_and_fresh_start_are_clean(tmp_path):
    assert len(Journal(tmp_path / "nope.jsonl", "t", planner="rules")) == 0
    path = tmp_path / "j.jsonl"
    path.write_text(json.dumps({"quote_id": "Q1", "verdict": "EXACT", "action": "APPROVE"}) + "\n",
                    encoding="utf-8")
    assert len(Journal(path, "t", fresh=True, planner="rules")) == 0
    assert path.read_text(encoding="utf-8") == ""


def test_same_inputs_give_the_same_task_id():
    assert task_id_for(ARTICLE, TRANSCRIPT) == task_id_for(ARTICLE, TRANSCRIPT)
    assert task_id_for(ARTICLE, TRANSCRIPT).startswith("quote-lock-")
