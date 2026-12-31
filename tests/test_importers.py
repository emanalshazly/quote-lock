"""Transcript formats: the same interview in 6 files must give the same verdicts."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from quote_lock.agent import QuoteLockAgent  # noqa: E402
from quote_lock.importers import UNKNOWN_SPEAKER, load_any  # noqa: E402

ARTICLE = (ROOT / "data" / "article_draft.md").read_text()
EXPECTED = ["EXACT", "EXACT", "MINOR_DRIFT", "MINOR_DRIFT", "MEANING_CHANGED", "MEANING_CHANGED",
            "WRONG_SPEAKER", "NOT_IN_TRANSCRIPT", "NOT_IN_TRANSCRIPT", "NOT_IN_TRANSCRIPT"]
LABELED = ["transcript_port_ellery.jsonl", "samples/interview_labeled.srt", "samples/interview_zoom.vtt",
           "samples/interview_voice_tags.vtt", "samples/interview_brackets.txt", "samples/interview_otter.txt"]


@pytest.mark.parametrize("name", LABELED)
def test_same_verdicts_in_every_labeled_format(name, tmp_path):
    rep = QuoteLockAgent(ROOT / "data" / name, planner="rules", trace_file=tmp_path / "t.jsonl").run(ARTICLE)
    assert [r["verdict"] for r in rep["quotes"]] == EXPECTED
    assert len(rep["quarantined_lines"]) == 1  # the injected slide, in every format


def test_no_speaker_labels_never_approves(tmp_path):
    f = ROOT / "data" / "samples" / "interview_youtube_no_speakers.srt"
    tr = load_any(f)
    assert not tr.labeled and all(l.speaker == UNKNOWN_SPEAKER for l in tr.lines)
    rep = QuoteLockAgent(f, planner="rules", trace_file=tmp_path / "t.jsonl").run(ARTICLE)
    actions = [r["action"] for r in rep["quotes"]]
    assert "APPROVE" not in actions
    assert all(r["verdict"] != "WRONG_SPEAKER" for r in rep["quotes"])
    # changed negation/number is still blocked even without labels
    assert [r["verdict"] for r in rep["quotes"]][4:6] == ["MEANING_CHANGED", "MEANING_CHANGED"]


def test_lowercase_phrase_is_not_a_speaker_label():
    tr = load_any(text="1\n00:00:01,000 --> 00:00:03,000\nDalia Voss: Hello.\n\n"
                       "2\n00:00:03,000 --> 00:00:05,000\nApproved statement from Mayor Voss: \"We win.\"\n", fmt="srt")
    assert {l.speaker for l in tr.lines} == {"Dalia Voss"}


def test_quote_inside_quotation_marks_is_reported_speech(tmp_path):
    tr = load_any(text='[00:00:01] Sam Okoro: The press release says "the barrier will pay for itself".\n'
                       "[00:00:09] Dalia Voss: We will see.\n", fmt="txt")
    rep = QuoteLockAgent(None, planner="rules", trace_file=tmp_path / "t.jsonl").run(
        "\u201cThe barrier will pay for itself,\u201d Sam Okoro said.", transcript=tr)
    assert rep["quotes"][0]["action"] != "APPROVE"
