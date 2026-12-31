"""Read real-world transcript formats into a Transcript.

Supported (format="auto" picks by extension, then by content):
  .jsonl   {"line", "t", "speaker", "text"} per line (the demo format)
  .srt     SubRip, from YouTube, Premiere, Descript, Otter exports
  .vtt     WebVTT, including Zoom/Teams style "Name: text" and <v Name> voice tags
  .txt     "[00:01:02] Name: text", "00:01:02 Name: text", "Name (00:01:02): text",
           "Name: text", or Otter style ("Name  0:04" on one line, the words below)

Cues are merged into sentence-level lines per speaker, because subtitle cues cut
sentences in half and a quote must be found in one place. Files with no speaker
labels get the speaker UNKNOWN_SPEAKER: Quote Lock then never calls a quote
EXACT or WRONG_SPEAKER on that file, it sends matches to an editor instead.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .transcript import Line, Transcript

UNKNOWN_SPEAKER = "Unknown speaker (no labels in file)"

_TS = r"(?:\d{1,2}:)?\d{1,2}:\d{2}(?:[.,]\d{1,3})?"
_CUE_TIME = re.compile(rf"^\s*({_TS})\s*-->\s*({_TS})")
# A speaker label is 1-4 capitalized name words (particles like al/de/van allowed), optionally
# followed by a short parenthetical: "Dalia Voss", "DR. LINA AL-SAYED", "UNKNOWN (screen-share text)".
# "Approved statement from Mayor Voss:" is NOT a label (lowercase words): it is part of what was said.
_NAME_WORD = r"(?:[A-Z][\w.'\-]*|al|el|de|da|di|du|la|le|van|von|bin|ibn|bint|abu)"
_LABEL = rf"{_NAME_WORD}(?:\s+{_NAME_WORD}){{0,3}}(?:\s*\([^()]{{1,30}}\))?"
_SPEAKER_PREFIX = re.compile(rf"^\s*(?:-\s*)?(?:\[([^\]]{{2,40}})\]|({_LABEL}))\s*:\s+(.+)$")
_VOICE = re.compile(r"<v(?:\.[^ >]+)?\s+([^>]+)>(.*?)(?:</v>|$)", re.S)
_TAGS = re.compile(r"</?[^>]+>")


def norm_ts(ts: str) -> str:
    ts = ts.replace(",", ".").split(".")[0]
    parts = [int(p) for p in ts.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    h, m, s = parts
    return f"{h:02d}:{m:02d}:{s:02d}"


def _split_speaker(text: str) -> tuple[str | None, str]:
    v = _VOICE.search(text)
    if v:
        return v.group(1).strip(), _TAGS.sub("", v.group(2)).strip()
    text = _TAGS.sub("", text).strip()
    m = _SPEAKER_PREFIX.match(text)
    if m:
        return (m.group(1) or m.group(2)).strip(), m.group(3).strip()
    return None, text


def _suspicious(text: str) -> bool:
    """Future AGI guardrail scan of ONE cue, before merging, so injected text can't be glued
    onto a real speaker's words (and get the real words quarantined with it)."""
    from fi.evals.guardrails.scanners import InvisibleCharScanner, JailbreakScanner, ScannerPipeline
    global _PIPE
    if _PIPE is None:
        _PIPE = ScannerPipeline([JailbreakScanner(), InvisibleCharScanner()])
    r = _PIPE.scan(text)
    return (not r.passed) or bool(r.flagged_by)


_PIPE = None


def _merge(cues: list[tuple[str, str | None, str]], max_chars: int = 500) -> list[Line]:
    """cues: (timestamp, speaker or None, text). Merge consecutive cues of one speaker
    until a sentence ends, so quotes split across cues are found in one line.
    A cue the guardrail flags always stays a line of its own."""
    lines: list[Line] = []
    cur: dict | None = None
    last_speaker = None
    for ts, spk, text in cues:
        if not text:
            continue
        speaker = spk or last_speaker or UNKNOWN_SPEAKER
        new_turn = spk is not None and spk != last_speaker
        flagged = _suspicious(text)
        if cur and (flagged or cur.get("flagged")):
            lines.append(Line(len(lines) + 1, cur["t"], cur["speaker"], cur["text"]))
            cur = None
        if flagged:
            cur = {"t": ts, "speaker": speaker, "text": text, "flagged": True}
            last_speaker = speaker
            continue
        if cur and (new_turn or speaker != cur["speaker"] or len(cur["text"]) > max_chars):
            lines.append(Line(len(lines) + 1, cur["t"], cur["speaker"], cur["text"]))
            cur = None
        if cur is None:
            cur = {"t": ts, "speaker": speaker, "text": text}
        else:
            cur["text"] += " " + text
        last_speaker = speaker
        if re.search(r"[.!?\u061f][\"'\u201d)]?$", text) and (spk is None):
            # unlabeled subtitles: one sentence per line
            lines.append(Line(len(lines) + 1, cur["t"], cur["speaker"], cur["text"]))
            cur = None
    if cur:
        lines.append(Line(len(lines) + 1, cur["t"], cur["speaker"], cur["text"]))
    return lines


def parse_subtitles(raw: str) -> list[Line]:
    """SRT and WebVTT."""
    raw = raw.replace("\r\n", "\n").lstrip("\ufeff")
    blocks = re.split(r"\n\s*\n", raw.strip())
    cues = []
    for b in blocks:
        rows = [r for r in b.split("\n") if r.strip()]
        idx = next((i for i, r in enumerate(rows) if _CUE_TIME.match(r)), None)
        if idx is None:
            continue
        ts = norm_ts(_CUE_TIME.match(rows[idx]).group(1))
        body = " ".join(rows[idx + 1:]).strip()
        spk, text = _split_speaker(body)
        cues.append((ts, spk, text))
    return _merge(cues)


_TXT_PATTERNS = [
    re.compile(rf"^\s*\[({_TS})\]\s*({_LABEL}):\s*(.+)$"),               # [00:01:02] Name: text
    re.compile(rf"^\s*({_TS})\s+({_LABEL}):\s*(.+)$"),                   # 00:01:02 Name: text
    re.compile(rf"^\s*({_NAME_WORD}(?:\s+{_NAME_WORD}){{0,3}})\s*\(({_TS})\)\s*:\s*(.+)$"),  # Name (00:01:02): text
]
_OTTER_HEAD = re.compile(rf"^\s*({_LABEL})\s{{2,}}({_TS})\s*$")  # Name  0:04


def parse_text(raw: str) -> list[Line]:
    rows = [r.rstrip() for r in raw.replace("\r\n", "\n").lstrip("\ufeff").split("\n")]
    cues = []
    pending: tuple[str, str] | None = None   # Otter: (speaker, ts) waiting for its text
    last_ts = "00:00:00"
    for r in rows:
        if not r.strip():
            continue
        m0 = _OTTER_HEAD.match(r)
        if m0:
            pending = (m0.group(1).strip(), norm_ts(m0.group(2)))
            continue
        if pending:
            cues.append((pending[1], pending[0], r.strip()))
            last_ts = pending[1]
            pending = None
            continue
        for i, p in enumerate(_TXT_PATTERNS):
            m = p.match(r)
            if m:
                if i == 2:
                    spk, ts, text = m.group(1), m.group(2), m.group(3)
                else:
                    ts, spk, text = m.group(1), m.group(2), m.group(3)
                last_ts = norm_ts(ts)
                cues.append((last_ts, spk.strip(), text.strip()))
                break
        else:
            spk, text = _split_speaker(r)
            cues.append((last_ts, spk, text))
    # each labeled row is its own turn in plain text, even when the same speaker repeats
    lines, prev = [], None
    for ts, spk, text in cues:
        if spk is None and lines:
            lines[-1].text += " " + text
            continue
        lines.append(Line(len(lines) + 1, ts, spk or UNKNOWN_SPEAKER, text))
        prev = spk
    return lines


def load_any(path: str | Path | None = None, text: str | None = None, fmt: str = "auto",
             name: str = "pasted transcript") -> Transcript:
    """Load from a file path or from raw text (the web demo pastes text)."""
    if path is not None:
        p = Path(path)
        text = p.read_text(encoding="utf-8-sig")
        name = str(p)
        if fmt == "auto":
            fmt = {".jsonl": "jsonl", ".srt": "srt", ".vtt": "vtt", ".txt": "txt"}.get(p.suffix.lower(), "auto")
    assert text is not None
    if fmt == "auto":
        head = text.lstrip("\ufeff \n")[:200]
        if head.startswith("{"):
            fmt = "jsonl"
        elif head.startswith("WEBVTT") or "-->" in text[:2000]:
            fmt = "srt"
        else:
            fmt = "txt"
    if fmt == "jsonl":
        rows = [json.loads(l) for l in text.splitlines() if l.strip()]
        lines = [Line(**r) for r in rows]
    elif fmt in ("srt", "vtt"):
        lines = parse_subtitles(text)
    else:
        lines = parse_text(text)
    if not lines:
        raise ValueError("No transcript lines found. Supported: .jsonl, .srt, .vtt, .txt")
    tr = Transcript(lines=lines, source=name)
    tr.format = fmt
    tr.labeled = any(l.speaker != UNKNOWN_SPEAKER for l in lines)
    return tr
