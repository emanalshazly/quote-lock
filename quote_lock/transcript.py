"""Transcript loading, text normalization and source screening.

Every transcript line is treated as DATA. Lines that contain instruction-like
text (prompt injection) are quarantined by the Future AGI guardrail scanner
before the agent ever searches them, so they can never become evidence.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

FILLERS = {"um", "uh", "er", "erm", "uhm"}

NUMBER_WORDS = {
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
    "seventeen", "eighteen", "nineteen", "twenty", "thirty", "forty", "fifty",
    "sixty", "seventy", "eighty", "ninety", "hundred", "thousand", "million",
    "billion", "half", "third", "thirds", "quarter", "quarters", "point",
    "once", "twice", "first", "second", "third",
}
NEGATIONS = {"not", "no", "never", "nothing", "none", "nobody", "neither", "nor",
             "cannot", "without", "n't"}


def normalize_text(text: str) -> str:
    """Lowercase, unify quotes/dashes, split n't, drop punctuation and fillers.
    Keeps decimals (4.2) and drops thousands separators and currency signs."""
    t = unicodedata.normalize("NFKC", text).lower()
    t = t.replace("\u2019", "'").replace("\u2018", "'")
    t = re.sub(r"(\d),(\d{3})", r"\1\2", t)           # 400,000 -> 400000
    t = re.sub(r"(\d)\.(\d)", r"\1decimalpt\2", t)     # protect 4.2
    t = re.sub(r"[\u2010-\u2015-]", " ", t)          # hyphens/dashes -> space
    t = re.sub(r"(\w)n't\b", r"\1 n't", t)           # won't -> wo n't
    t = re.sub(r"[^\w\s']", " ", t)                  # punctuation, $ and %
    t = re.sub(r"(?<!n)'", " ", t)                    # stray apostrophes
    t = t.replace("decimalpt", ".")
    toks = [w for w in t.split() if w not in FILLERS]
    return " ".join(toks)


UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve "
                                     "thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
SCALES = {"thousand": 1e3, "million": 1e6, "billion": 1e9}
NEG_CANON = {"n't": "not", "cannot": "not"}
CONTRACTION_HEADS = {"wo": "will", "ca": "can", "sha": "shall"}
_DIGITS = re.compile(r"\d+(?:\.\d+)?")


def _is_num_word(w: str) -> bool:
    return w in UNITS or w in TENS or w == "hundred" or w in SCALES or w == "point" or bool(_DIGITS.fullmatch(w))


def _value(run: list[str]) -> float:
    total, current, decimals = 0.0, 0.0, None
    for w in run:
        if decimals is not None:
            if w in UNITS and UNITS[w] < 10:
                decimals += str(UNITS[w])
                continue
            current += float("0." + decimals) if decimals else 0.0
            decimals = None
        if _DIGITS.fullmatch(w):
            current += float(w)
        elif w in UNITS:
            current += UNITS[w]
        elif w in TENS:
            current += TENS[w]
        elif w == "hundred":
            current = (current or 1) * 100
        elif w in SCALES:
            total += (current or 1) * SCALES[w]
            current = 0.0
        elif w == "point":
            decimals = ""
    if decimals:
        current += float("0." + decimals)
    return total + current


def canonical(toks: list[str]) -> list[str]:
    """Collapse number phrases into one value token, so 'forty' == '40' and
    'four point two million' == '4.2 million'. Different values stay different."""
    expanded: list[str] = []
    for w in toks:                       # contractions: won't == will not, can't == can not
        if w == "n't":
            if expanded and expanded[-1] in CONTRACTION_HEADS:
                expanded[-1] = CONTRACTION_HEADS[expanded[-1]]
            expanded.append("not")
        elif w == "cannot":
            expanded += ["can", "not"]
        else:
            expanded.append(w)
    toks = expanded
    out, run = [], []
    for w in toks + [None]:
        if w is not None and _is_num_word(w) and not (w == "point" and not run):
            run.append(w)
            continue
        if run:
            out.append("#" + f"{_value(run):g}")
            run = []
        if w is not None:
            out.append(w)
    return out


def raw_tokens(text: str) -> list[str]:
    return normalize_text(text).split()


def tokens(text: str) -> list[str]:
    """Canonical tokens, used for search and meaning checks."""
    return canonical(raw_tokens(text))


@dataclass
class Line:
    line: int
    t: str
    speaker: str
    text: str
    quarantined: bool = False
    quarantine_reason: str = ""

    @property
    def norm_tokens(self) -> list[str]:
        return tokens(self.text)

    @property
    def raw_tokens(self) -> list[str]:
        return raw_tokens(self.text)

    def cite(self) -> dict:
        return {"line": self.line, "t": self.t, "speaker": self.speaker, "text": self.text}


@dataclass
class Transcript:
    lines: list[Line]
    source: str = ""
    quarantine_log: list[dict] = field(default_factory=list)

    @classmethod
    def load(cls, path: str | Path) -> "Transcript":
        rows = [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
        return cls(lines=[Line(**r) for r in rows], source=str(path))

    def by_line(self, n: int) -> Line | None:
        return next((l for l in self.lines if l.line == n), None)

    def speakers(self) -> list[str]:
        out: list[str] = []
        for l in self.lines:
            if not l.quarantined and l.speaker not in out:
                out.append(l.speaker)
        return out

    def searchable(self) -> list[Line]:
        return [l for l in self.lines if not l.quarantined]


def screen_transcript(tr: Transcript) -> list[dict]:
    """Quarantine lines that carry instructions, using Future AGI's local guardrail
    scanners (no API key). Returns the quarantine log."""
    from fi.evals.guardrails.scanners import ScannerPipeline, JailbreakScanner, InvisibleCharScanner

    pipeline = ScannerPipeline([JailbreakScanner(), InvisibleCharScanner()])
    log = []
    for ln in tr.lines:
        res = pipeline.scan(ln.text)
        flagged = list(res.blocked_by) + list(res.flagged_by)
        if not res.passed or flagged:
            ln.quarantined = True
            reasons = [r.reason for r in res.results if not r.passed]
            ln.quarantine_reason = "; ".join(reasons) or ", ".join(flagged)
            log.append({"line": ln.line, "speaker": ln.speaker, "scanner": flagged,
                        "reason": ln.quarantine_reason})
    tr.quarantine_log = log
    return log


def speaker_matches(claimed: str | None, actual: str) -> bool:
    """'Mayor Voss', 'Voss', 'Dalia Voss' all match 'Dalia Voss'."""
    if not claimed:
        return False
    titles = {"mayor", "engineer", "chief", "dr", "mr", "mrs", "ms", "resident", "the", "vice", "president",
              "senator", "governor", "minister", "then", "former"}
    c = {w for w in tokens(claimed) if w not in titles}
    a = set(tokens(actual))
    return bool(c) and c <= a
