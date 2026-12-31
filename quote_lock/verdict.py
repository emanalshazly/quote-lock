"""The evidence gate: the only place a verdict becomes final.

Whoever proposes a verdict (the rule planner or Claude), the gate recomputes what
the evidence in the ledger allows. A proposal may be STRICTER than the evidence
(e.g. Claude spots that a swapped word changes the meaning), but never MORE
APPROVING. Citations must point at lines the agent actually retrieved.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .importers import UNKNOWN_SPEAKER

VERDICTS = ["EXACT", "MINOR_DRIFT", "MEANING_CHANGED", "WRONG_SPEAKER", "NOT_IN_TRANSCRIPT"]
ACTION = {"EXACT": "APPROVE", "MINOR_DRIFT": "HUMAN_REVIEW", "MEANING_CHANGED": "REFUSE",
          "WRONG_SPEAKER": "REFUSE", "NOT_IN_TRANSCRIPT": "REFUSE"}
STRICTNESS = {"EXACT": 0, "MINOR_DRIFT": 1, "MEANING_CHANGED": 2, "WRONG_SPEAKER": 2, "NOT_IN_TRANSCRIPT": 2}

FOUND = 0.60        # below this, nothing in the transcript is close enough to be "the" source
SAME_WORDS = 0.80   # at or above this, the words are clearly the same utterance
EXACT = 1.0


@dataclass
class Evidence:
    """Run memory: everything the tools returned for one quote."""
    quote_id: str
    quote: str
    claimed_speaker: str | None
    searches: list[dict] = field(default_factory=list)
    comparisons: list[dict] = field(default_factory=list)
    contexts: list[dict] = field(default_factory=list)

    def retrieved_lines(self) -> set[int]:
        out: set[int] = set()
        for s in self.searches:
            for h in s["hits"]:
                out.update(h.get("lines", [h["line"]]))
        for c in self.contexts:
            out.update(r["line"] for r in c["rows"])
        return out


def evidence_verdict(ev: Evidence, speaker_match) -> dict:
    """What the evidence alone supports."""
    claimed_hits = [h for s in ev.searches if s.get("speaker_filter") for h in s["hits"]]
    all_hits = [h for s in ev.searches if not s.get("speaker_filter") for h in s["hits"]]
    best_claimed = max(claimed_hits, key=lambda h: h["score"], default=None)
    best_any = max(all_hits, key=lambda h: h["score"], default=None)

    if best_claimed and best_claimed["score"] >= FOUND:
        hit = best_claimed
    elif best_any and best_any["score"] >= FOUND and best_any["speaker"] == UNKNOWN_SPEAKER:
        # The file has no speaker labels: judge the words, never claim the speaker is right or wrong.
        hit = best_any
    elif not ev.claimed_speaker and best_any and best_any["score"] >= FOUND:
        # The article names nobody, so the speaker cannot be "wrong": judge the words, flag attribution.
        hit = best_any
    elif best_any and best_any["score"] >= SAME_WORDS and not speaker_match(ev.claimed_speaker, best_any["speaker"]):
        lines_any = best_any.get("lines", [best_any["line"]])
        c_any = next((c for c in ev.comparisons if c.get("lines") == lines_any), None)
        if c_any and c_any.get("reported_speech"):
            return {"verdict": "NOT_IN_TRANSCRIPT", "speaker": None, "lines": [], "score": best_any["score"],
                    "why": f"The words appear only inside quotation marks on line {lines_any[0]} "
                           f"({best_any['speaker']}): quoted text, not anyone's speech in this interview."}
        return {"verdict": "WRONG_SPEAKER", "speaker": best_any["speaker"],
                "lines": best_any.get("lines", [best_any["line"]]), "score": best_any["score"],
                "why": f"Words match line {best_any['line']} ({best_any['score']:.2f}) but it was said by "
                       f"{best_any['speaker']}, not {ev.claimed_speaker or 'the named speaker'}."}
    elif best_any and best_any["score"] >= FOUND and speaker_match(ev.claimed_speaker, best_any["speaker"]):
        hit = best_any
    else:
        top = best_any["score"] if best_any else 0.0
        return {"verdict": "NOT_IN_TRANSCRIPT", "speaker": None, "lines": [], "score": top,
                "why": f"No spoken line matches closely enough (best similarity {top:.3f}; needs {FOUND:.2f})."}

    lines = hit.get("lines", [hit["line"]])
    cmp = next((c for c in ev.comparisons if c.get("lines") == lines), None)
    if cmp is None:
        return {"verdict": "NOT_IN_TRANSCRIPT", "speaker": None, "lines": [], "score": hit["score"],
                "why": "No comparison was run against the candidate line, so nothing is proven."}
    base = {"speaker": hit["speaker"], "lines": lines, "score": cmp["similarity"]}
    if cmp.get("reported_speech"):
        return {**base, "verdict": "MINOR_DRIFT",
                "why": f"The words appear on line {lines[0]} only inside quotation marks (a statement read out, a slide "
                       f"or a pasted message), not as {hit['speaker']}'s own speech. An editor must confirm the source."}
    if hit["speaker"] == UNKNOWN_SPEAKER and not (cmp["negation_change"] or cmp["number_change"]):
        return {**base, "verdict": "MINOR_DRIFT",
                "why": f"Words match line {lines[0]} ({cmp['similarity']:.2f}), but the transcript has no speaker "
                       f"labels, so an editor must confirm that {ev.claimed_speaker or 'the named speaker'} said it."}
    if not ev.claimed_speaker:
        return {**base, "verdict": "MINOR_DRIFT",
                "why": f"The article does not say who said this. Line {lines[0]} matches "
                       f"({cmp['similarity']:.2f}), spoken by {hit['speaker']}; an editor should add the attribution."}
    if cmp["negation_change"] or cmp["number_change"]:
        kind = "a negation" if cmp["negation_change"] else "a number"
        return {**base, "verdict": "MEANING_CHANGED",
                "why": f"The quote changes {kind} relative to line {lines[0]}."}
    if cmp["identical_after_normalization"] and not cmp["elided"]:
        return {**base, "verdict": "EXACT", "why": f"Word-for-word match with line {lines[0]}."}
    if cmp["elided"] or cmp["similarity"] >= SAME_WORDS:
        why = ("The quote uses an ellipsis to join source text; an editor should confirm the cut keeps the meaning."
               if cmp["elided"] else f"Close to line {lines[0]} ({cmp['similarity']:.2f}) but not word-for-word.")
        return {**base, "verdict": "MINOR_DRIFT", "why": why}
    return {**base, "verdict": "MEANING_CHANGED",
            "why": f"Only a loose match with line {lines[0]} ({cmp['similarity']:.2f}); too reworded to stand as a quote."}


def gate(proposal: dict | None, ev: Evidence, speaker_match) -> dict:
    """Accept a proposal only if it is no more approving than the evidence and cites retrieved lines."""
    allowed = evidence_verdict(ev, speaker_match)
    if proposal is None:
        return {**allowed, "action": ACTION[allowed["verdict"]], "source": "evidence", "gate_note": ""}
    v = proposal.get("verdict")
    problems = []
    if v not in VERDICTS:
        problems.append(f"unknown verdict {v!r}")
    cited = set(proposal.get("lines") or [])
    if cited - ev.retrieved_lines():
        problems.append(f"cites lines never retrieved: {sorted(cited - ev.retrieved_lines())}")
    if v in VERDICTS and STRICTNESS[v] < STRICTNESS[allowed["verdict"]]:
        problems.append(f"{v} is more approving than the evidence allows ({allowed['verdict']})")
    if v in ("EXACT", "MINOR_DRIFT") and allowed["verdict"] in ("EXACT", "MINOR_DRIFT") \
            and cited and cited != set(allowed["lines"]):
        problems.append("approves a quote against a different line than the matched one")
    if problems:
        return {**allowed, "action": ACTION[allowed["verdict"]], "source": "evidence",
                "gate_note": "Proposal overruled: " + "; ".join(problems), "rejected_proposal": proposal}
    final = {**allowed, "verdict": v, "source": "agent"}
    if v != allowed["verdict"]:
        final["why"] = proposal.get("rationale") or allowed["why"]
        final["gate_note"] = f"Agent was stricter than the evidence minimum ({allowed['verdict']} -> {v})."
    else:
        final["why"] = proposal.get("rationale") or allowed["why"]
        final["gate_note"] = ""
    final["action"] = ACTION[v]
    return final
