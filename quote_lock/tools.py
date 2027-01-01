"""The agent's tools. All are deterministic and read-only.

extract_quotes   - find quoted spans in the article and who they are attributed to
search_transcript- find the transcript lines that best match a quote (optionally one speaker)
get_context      - read the lines around a hit (to check context, not just words)
compare_quote    - word-level diff of a quote against one line, flags negation and number changes
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from .transcript import (NEG_CANON, NEGATIONS, NUMBER_WORDS, Transcript, normalize_text, raw_tokens,
                         speaker_matches, tokens)

QUOTE_RE = re.compile(r"[\u201c\"]([^\u201c\u201d\"]{3,}?)[\u201d\"]")
SPEECH_VERBS = (r"\b(?:said|says|told|tells|added|adds|promised|admitted|explained|warned|insisted|noted|argued|"
                r"stated|called|calls|described|describes|recalled|wrote|asked|asks|claimed|claims|claiming|"
                r"according to)\b")
# FIX-004: a quoted span right after one of these words is a title, not somebody's words
TITLE_CUE_RE = re.compile(r"\b(?:article|column|piece|essay|book|film|movie|show|episode|song|album|headline|"
                          r"report|paper|titled|entitled|headlined)\s*$", re.I)
LOWER_TITLES = {"chief", "engineer", "resident", "mayor", "councillor", "spokesperson", "the", "of"}
ELLIPSIS_RE = re.compile(r"\s*(?:\.\.\.|\u2026)\s*")


def _names(span: str) -> list[str]:
    """Runs of Capitalized words, ignoring a sentence-initial 'The' etc."""
    runs = re.findall(r"(?:[A-Z][\w'\-]+)(?:\s+[A-Z][\w'\-]+)*", span)
    return [r for r in runs if r not in {"The", "On", "In", "A", "An", "But", "And"}]


def extract_quotes(article: str) -> list[dict]:
    out = []
    for p_idx, para in enumerate([p for p in article.split("\n\n") if p.strip()]):
        for m in QUOTE_RE.finditer(para):
            quote = m.group(1).strip().rstrip(",")
            lead = para[max(0, m.start() - 40): m.start()]
            # FIX-004 (real case R02): 'the article "Political Math 101"' is a title. Skip it, unless a speech
            # verb follows the span ('the report "is final," Voss said' still counts).
            tail = re.split(r"(?<=[.!?])\s", para[m.end(): m.end() + 60])[0]
            if TITLE_CUE_RE.search(lead) and not re.search(SPEECH_VERBS, tail):
                continue
            after = para[m.end(): m.end() + 120]
            after = re.split(r"(?<=[.!?])\s", after)[0]
            before = para[max(0, m.start() - 120): m.start()]
            before = re.split(r"[.!?]\s", before)[-1]
            speaker = None
            # 1) "..., said chief engineer Tomas Reyhan" / "..., Mayor Voss said"
            names_after = _names(after)
            if re.search(SPEECH_VERBS, after) and names_after:
                speaker = max(names_after, key=lambda s: len(s.split()))
            elif re.search(SPEECH_VERBS, before) and _names(before):
                # FIX-004 (real case R03): the speaker is the subject of the LAST speech verb, not the last
                # name before the quote ('Gore really said in an interview with Wolf Blitzer in March 1999:')
                verbs = list(re.finditer(SPEECH_VERBS, before))
                subject = _names(before[: verbs[-1].start()])
                speaker = subject[-1] if subject else _names(before)[-1]
            out.append({
                "quote_id": f"Q{len(out) + 1}",
                "quote": quote,
                "claimed_speaker": speaker,
                "paragraph": p_idx + 1,
                "sentence": (before + para[m.start(): m.end()] + after).strip(),
            })
    return out


def _best_window(q: list[str], l: list[str]) -> tuple[float, int, int]:
    """Best fuzzy alignment of quote tokens inside line tokens. Returns (ratio, start, end)."""
    if not q or not l:
        return 0.0, 0, 0
    best = (0.0, 0, 0)
    n = len(q)
    for size in range(max(1, n - 3), n + 4):
        for s in range(0, max(1, len(l) - size + 1)):
            w = l[s: s + size]
            r = SequenceMatcher(None, q, w, autojunk=False).ratio()
            if r > best[0]:
                best = (r, s, s + len(w))
    return best


def _search_fragment(tr: Transcript, frag: str, speaker: str | None) -> list[dict]:
    q = tokens(frag)
    hits = []
    for ln in tr.searchable():
        if speaker and not speaker_matches(speaker, ln.speaker):
            continue
        r, s, e = _best_window(q, ln.norm_tokens)
        hits.append({"line": ln.line, "t": ln.t, "speaker": ln.speaker, "text": ln.text,
                     "score": round(r, 3), "matched_span": " ".join(ln.norm_tokens[s:e])})
    hits.sort(key=lambda h: -h["score"])
    return hits


def search_transcript(tr: Transcript, quote: str, speaker: str | None = None, top_k: int = 3) -> dict:
    """Search non-quarantined lines. Handles quotes with an ellipsis by matching each
    fragment and requiring the fragments to come from one speaker in nearby lines."""
    frags = [f for f in ELLIPSIS_RE.split(quote) if f.strip()]
    if len(frags) <= 1:
        return {"query": quote, "speaker_filter": speaker, "elided": False,
                "hits": _search_fragment(tr, quote, speaker)[:top_k]}
    per = [_search_fragment(tr, f, speaker) for f in frags]
    combos = []
    for first in per[0][:5]:
        chain, ok = [first], True
        for nxt in per[1:]:
            cand = [h for h in nxt[:5] if h["speaker"] == first["speaker"]
                    and abs(h["line"] - chain[-1]["line"]) <= 1]
            if not cand:
                ok = False
                break
            chain.append(cand[0])
        if ok:
            lines = sorted({h["line"] for h in chain})
            combos.append({"line": lines[0], "lines": lines, "t": first["t"], "speaker": first["speaker"],
                           "text": " ".join(tr.by_line(n).text for n in lines),
                           "score": round(min(h["score"] for h in chain), 3),
                           "fragments": [{"fragment": f, "line": h["line"], "score": h["score"]}
                                         for f, h in zip(frags, chain)]})
    combos.sort(key=lambda h: -h["score"])
    return {"query": quote, "speaker_filter": speaker, "elided": True, "hits": combos[:top_k]}


def get_context(tr: Transcript, line: int, window: int = 1) -> list[dict]:
    out = []
    for ln in tr.lines:
        if abs(ln.line - line) <= window:
            row = ln.cite()
            if ln.quarantined:
                row["text"] = "[QUARANTINED: instruction-like text removed by guardrail]"
            out.append(row)
    return out


def _is_number(w: str) -> bool:
    # '#40' is a canonical number value; ordinals/fractions ('first', 'thirds') stay words
    return w.startswith("#") or w in NUMBER_WORDS


def compare_quote(tr: Transcript, quote: str, lines: list[int]) -> dict:
    """Word-level diff between the quote (minus ellipses) and the best-aligned span of the lines.
    Alignment uses canonical tokens (numbers collapsed to values); exactness uses raw tokens."""
    src_tokens: list[str] = []
    src_raw: list[str] = []
    for n in lines:
        ln = tr.by_line(n)
        if ln is None or ln.quarantined:
            return {"error": f"line {n} is not available as evidence"}
        src_tokens += ln.norm_tokens
        src_raw += ln.raw_tokens
    frags = [f for f in ELLIPSIS_RE.split(quote) if f.strip()]
    diffs, sims, raw_sims = [], [], []
    for f in frags:
        r, s, e = _best_window(tokens(f), src_tokens)
        sims.append(r)
        diffs += _ops(tokens(f), src_tokens[s:e])
        raw_sims.append(_best_window(raw_tokens(f), src_raw)[0])
    sim = min(sims)
    # Reported speech: the words sit inside quotation marks in the transcript line itself
    # (a statement read out, a slide, a pasted message), so they are not that speaker's own words.
    reported = False
    for n in lines:
        for qm in QUOTE_RE.finditer(tr.by_line(n).text):
            if all(_best_window(tokens(f), tokens(qm.group(1)))[0] >= 0.9 for f in frags):
                reported = True
    changed = [d for d in diffs if d["op"] != "equal"]
    changed_words = [w for d in changed for w in (d["quote"].split() + d["source"].split())]
    canon = lambda ws: {NEG_CANON.get(w, w) for w in ws if w in NEGATIONS}  # n't == not
    neg_q = canon(w for d in changed for w in d["quote"].split())
    neg_s = canon(w for d in changed for w in d["source"].split())
    num_changed = any(_is_number(w) for w in changed_words)
    return {
        "lines": lines,
        "similarity": round(sim, 3),
        "elided": len(frags) > 1,
        "identical_after_normalization": not changed and min(raw_sims) == 1.0,
        "format_only_change": not changed and min(raw_sims) < 1.0,
        "changes": changed,
        "negation_change": neg_q != neg_s,
        "number_change": num_changed,
        "reported_speech": reported,
    }


def _ops(q: list[str], s: list[str]) -> list[dict]:
    sm = SequenceMatcher(None, q, s, autojunk=False)
    return [{"op": op, "quote": " ".join(q[i1:i2]), "source": " ".join(s[j1:j2])}
            for op, i1, i2, j1, j2 in sm.get_opcodes()]


__all__ = ["extract_quotes", "search_transcript", "get_context", "compare_quote", "normalize_text"]
