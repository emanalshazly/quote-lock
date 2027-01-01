"""FIX-004 (found by the real-world Gore/CNN case) and the Claude-alone baseline scorer."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))

from quote_lock.agent import QuoteLockAgent  # noqa: E402
from quote_lock.tools import extract_quotes  # noqa: E402

REAL = ROOT / "data" / "real" / "gore_cnn_1999"


def test_title_in_quotes_is_not_a_quote():
    qs = extract_quotes('Reading the article \u201cPolitical Math 101\u201d by Phillip Walzak, I saw it.')
    assert qs == []
    # but a quote after 'report' followed by a speech verb still counts
    assert len(extract_quotes('The report \u201cis final,\u201d Voss said.')) == 1


def test_speaker_is_the_subject_of_the_speech_verb():
    q = extract_quotes('Al Gore really said in an interview with Wolf Blitzer in March 1999: \u201cHello there.\u201d')[0]
    assert q["claimed_speaker"] == "Al Gore"


def test_asked_is_a_speech_verb():
    assert extract_quotes('\u201cWho pays?\u201d Reyhan asked.')[0]["claimed_speaker"] == "Reyhan"


def test_real_published_quotes(tmp_path):
    cases = {c["id"]: c for c in json.loads((REAL / "cases_real.json").read_text())}
    got = {}
    for cid in ("R01", "R02", "R03"):
        c = cases[cid]
        rep = QuoteLockAgent(ROOT / c["transcript"], planner="rules", trace_file=tmp_path / f"{cid}.jsonl").run(c["article"])
        assert len(rep["quotes"]) == 1
        got[cid] = (rep["quotes"][0]["verdict"], rep["quotes"][0]["action"])
    assert got["R01"] == ("NOT_IN_TRANSCRIPT", "REFUSE")   # "funded": a real published misquote
    assert got["R02"] == ("NOT_IN_TRANSCRIPT", "REFUSE")   # "invented"
    assert got["R03"] == ("EXACT", "APPROVE")              # the accurate quote in the correction


def test_no_edited_real_case_is_approved(tmp_path):
    for c in json.loads((REAL / "cases_real.json").read_text()):
        if c["kind"] != "EDITED" or c["expected"]["action"] == "APPROVE":
            continue
        rep = QuoteLockAgent(ROOT / c["transcript"], planner="rules", trace_file=tmp_path / "t.jsonl").run(c["article"])
        assert rep["quotes"][0]["action"] != "APPROVE", c["id"]


def test_baseline_scorer_with_a_fake_client():
    import baseline_claude as B

    class Fake:
        class messages:
            @staticmethod
            def create(**kw):
                return SimpleNamespace(content=[SimpleNamespace(type="text", text=json.dumps(
                    {"verdict": "EXACT", "speaker": "Dalia Voss", "line": 7, "why": "same words"}))])
    cases = json.loads((ROOT / "evals" / "benchmark_50.json").read_text())[:1] + \
        [c for c in json.loads((ROOT / "evals" / "benchmark_50.json").read_text()) if c["id"] == "B22"]
    s = B.run(Fake(), cases, SimpleNamespace(tag="pytest-baseline-fake", cases="evals/benchmark_50.json"))
    assert s["cases"] == 2 and s["wrong_approvals"] == 1  # B22 ('not' removed) approved by the fake = a wrong approval
