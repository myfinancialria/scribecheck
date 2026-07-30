"""Transcript and note parsing. No model involved — this half must be reproducible."""

from __future__ import annotations

import re

from .types import Claim, Turn

_CUE = re.compile(r"^(\d{2}:\d{2}(?::\d{2})?)\s+(\w+):\s*(.+)$")


def parse_transcript(raw: str) -> list[Turn]:
    """Parse `MM:SS SPEAKER: text` lines. Blank lines and comments are skipped."""
    turns: list[Turn] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = _CUE.match(line)
        if not m:
            continue
        turns.append(
            Turn(idx=len(turns), start=m.group(1), speaker=m.group(2).lower(), text=m.group(3).strip())
        )
    return turns


def transcript_text(turns: list[Turn]) -> str:
    return "\n".join(f"{t.start} {t.speaker}: {t.text}" for t in turns)


_SENT_END = re.compile(r"(?<=[.;])\s+|\n+")


def segment_note(raw: str) -> list[Claim]:
    """Split a note into atomic claims, keeping byte offsets so the UI can highlight.

    Section headers (`Assessment:`) are dropped — they assert nothing on their own.
    """
    claims: list[Claim] = []
    pos = 0
    for chunk in _SENT_END.split(raw):
        if chunk is None:
            continue
        start = raw.find(chunk, pos)
        if start == -1:
            continue
        pos = start + len(chunk)
        text = chunk.strip()
        if len(text) < 8:
            continue
        if re.fullmatch(r"[A-Z][A-Za-z /]+:", text):
            continue
        # A bare header glued to its content ("Plan: increase dose") keeps the content.
        text = re.sub(r"^[A-Z][A-Za-z /]+:\s*", "", text)
        if len(text) < 8:
            continue
        offset = raw.find(text, start)
        claims.append(Claim(idx=len(claims), text=text, start=offset, end=offset + len(text)))
    return claims
