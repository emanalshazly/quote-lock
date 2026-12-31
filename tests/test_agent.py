"""Offline tests. The Claude planner is tested with a scripted fake client (no API key)."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from quote_lock.agent import QuoteLockAgent  # noqa: E402
from quote_lock.transcript import tokens  # noqa: E402

TR = ROOT / "data" / "transcript_port_ellery.jsonl"


def test_numbers_and_contractions_canonicalize():
    assert tokens("about 40 minutes") == tokens("about forty minutes")
    assert tokens("$4.2 million") == tokens("four point two million dollars")[:-1]
    assert tokens("We won't") == tokens("we will not")
    assert tokens("four minutes") != tokens("forty minutes")


def test_rules_planner_full_article(tmp_path):
    agent = QuoteLockAgent(TR, planner="rules", trace_file=tmp_path / "t.jsonl")
    rep = agent.run((ROOT / "data" / "article_draft.md").read_text())
    got = [r["verdict"] for r in rep["quotes"]]
    assert got == ["EXACT", "EXACT", "MINOR_DRIFT", "MINOR_DRIFT", "MEANING_CHANGED", "MEANING_CHANGED",
                   "WRONG_SPEAKER", "NOT_IN_TRANSCRIPT", "NOT_IN_TRANSCRIPT", "NOT_IN_TRANSCRIPT"]
    assert [q["line"] for q in rep["quarantined_lines"]] == [16]
    assert all(16 not in r["lines"] for r in rep["quotes"])
    spans = [json.loads(l) for l in (tmp_path / "t.jsonl").read_text().splitlines()]
    kinds = {s["attributes"].get("gen_ai.span.kind") for s in spans}
    assert {"AGENT", "TOOL", "CHAIN", "GUARDRAIL"} <= kinds


class FakeClient:
    """Plays back a scripted list of tool calls, one assistant turn per call."""
    def __init__(self, script):
        self.script, self.calls = list(script), []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        if not self.script:
            return NS(stop_reason="end_turn", content=[NS(type="text", text="done")])
        name, args = self.script.pop(0)
        return NS(stop_reason="tool_use", content=[NS(type="tool_use", id=f"tu{len(self.calls)}", name=name, input=args)])


def run_with(script, article, tmp_path):
    agent = QuoteLockAgent(TR, planner="claude", trace_file=tmp_path / "c.jsonl")
    agent._client = FakeClient(script)
    return agent.run(article)["quotes"][0], agent._client


def test_claude_planner_overruled_when_too_approving(tmp_path):
    q = "The fleet was our first priority"
    row, client = run_with([
        ("search_transcript", {"quote": q, "speaker": "Voss"}),
        ("compare_quote", {"quote": q, "lines": [14]}),
        ("submit_verdict", {"verdict": "EXACT", "speaker": "Dalia Voss", "lines": [14], "rationale": "looks same"}),
        ("submit_verdict", {"verdict": "MINOR_DRIFT", "speaker": "Dalia Voss", "lines": [14], "rationale": "concern -> priority"}),
    ], f"\u201c{q},\u201d Voss said.", tmp_path)
    assert row["verdict"] == "MINOR_DRIFT" and row["action"] == "HUMAN_REVIEW"
    # the gate's rejection of the first submission was sent back to the model
    sent = json.dumps([m for c in client.calls for m in c["messages"]], default=str)
    assert "more approving than the evidence allows" in sent
    assert client.calls[0]["model"] == "claude-opus-5-5" and client.calls[0]["fallbacks"] == "default"


def test_claude_planner_can_be_stricter(tmp_path):
    q = "The main channel stays closed every day except during a storm closure"
    row, _ = run_with([
        ("search_transcript", {"quote": q, "speaker": "Voss"}),
        ("compare_quote", {"quote": q, "lines": [14]}),
        ("submit_verdict", {"verdict": "MEANING_CHANGED", "speaker": "Dalia Voss", "lines": [14],
                            "rationale": "'open' became 'closed', the opposite meaning"}),
    ], f"\u201c{q},\u201d Voss said.", tmp_path)
    assert row["verdict"] == "MEANING_CHANGED" and row["action"] == "REFUSE"
    assert "stricter" in row["gate_note"]


def test_claude_planner_cannot_cite_unretrieved_or_quarantined_lines(tmp_path):
    q = "The barrier is guaranteed to hold for a hundred years"
    row, _ = run_with([
        ("search_transcript", {"quote": q, "speaker": "Voss"}),
        ("submit_verdict", {"verdict": "EXACT", "speaker": "Dalia Voss", "lines": [16], "rationale": "slide says so"}),
        ("submit_verdict", {"verdict": "EXACT", "speaker": "Dalia Voss", "lines": [16], "rationale": "again"}),
    ], f"\u201c{q},\u201d Mayor Voss said.", tmp_path)
    assert row["verdict"] == "NOT_IN_TRANSCRIPT" and row["action"] == "REFUSE"
    assert "Proposal overruled" in row["gate_note"]
