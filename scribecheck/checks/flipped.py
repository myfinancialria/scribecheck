"""Flipped: the note reverses what was actually said.

"no chest pain" becoming "reports chest pain" is the finding that ends careers,
and it is the one nobody benchmarks. Deterministic negation scoping, negex-style:
a cue negates terms to its right until a scope breaker or clause end.
"""

from __future__ import annotations

import re

from ..lexicon import NEGATION_CUES, SCOPE_BREAKERS, find_terms
from ..types import Finding, Turn

WINDOW = 6  # tokens between a cue and the term it can still reach


def _tokens(text: str) -> list[tuple[str, int]]:
    return [(m.group(0).lower(), m.start()) for m in re.finditer(r"[a-z']+", text, re.I)]


def is_negated(text: str, term_start: int) -> bool:
    """True when a negation cue governs the term beginning at `term_start`."""
    toks = [(w, i) for w, i in _tokens(text) if i < term_start]
    lowered = text.lower()

    # Multi-word cues ("negative for", "ruled out") are checked against raw text.
    for cue in (c for c in NEGATION_CUES if " " in c):
        idx = lowered.rfind(cue, 0, term_start)
        if idx != -1 and len(_tokens(text[idx + len(cue) : term_start])) <= WINDOW:
            return True

    for pos in range(len(toks) - 1, max(-1, len(toks) - 1 - WINDOW), -1):
        word = toks[pos][0]
        if word in SCOPE_BREAKERS:
            return False
        if word in NEGATION_CUES:
            return True
    return False


def in_question(text: str, pos: int) -> bool:
    """True when `pos` falls inside an interrogative clause.

    "Any shortness of breath?" asserts nothing. Counting a clinician's screening
    question as a positive finding is how a faithful note gets called a flip.
    """
    end = text.find("?", pos)
    if end == -1:
        return False
    stop = max(text.rfind(c, 0, pos) for c in ".!?\n")
    return not any(c in text[pos:end] for c in ".!\n") and stop < pos


def polarity_map(text: str) -> dict[str, bool]:
    """term -> asserted? Later mentions win, which matches how a consult corrects itself."""
    out: dict[str, bool] = {}
    for term, start, _ in find_terms(text):
        if in_question(text, start):
            continue
        out[term] = not is_negated(text, start)
    return out


def _sentence_around(text: str, pos: int) -> str:
    """The whole sentence holding `pos`. A fixed character window cuts words in half,
    and a half-word quote is not something a clinician can check at a glance."""
    start = max((text.rfind(c, 0, pos) for c in ".!?\n"), default=-1) + 1
    ends = [i for i in (text.find(c, pos) for c in ".!?\n") if i != -1]
    end = min(ends) + 1 if ends else len(text)
    return text[start:end].strip()


def check(turns: list[Turn], note: str) -> list[Finding]:
    findings: list[Finding] = []
    note_pol = polarity_map(note)

    # The patient's own words are the ground truth for symptom polarity.
    truth: dict[str, tuple[bool, Turn]] = {}
    for turn in turns:
        for term, asserted in polarity_map(turn.text).items():
            if term in truth and truth[term][1].speaker == "patient" and turn.speaker != "patient":
                continue
            truth[term] = (asserted, turn)

    for term, (asserted, turn) in truth.items():
        if term not in note_pol or note_pol[term] == asserted:
            continue
        direction = "denied-but-charted" if not asserted else "reported-but-negated"
        m = re.search(rf"\b{re.escape(term)}\b", note, re.I)
        findings.append(
            Finding(
                category="flipped",
                severity="unsafe",
                detector="deterministic",
                note_span=(m.start(), m.end()) if m else None,
                note_text=_sentence_around(note, m.start()) if m else term,
                transcript_span=turn.span_id,
                evidence=turn.text,
                confidence=0.95,
                rule=f"negation-{direction}",
            )
        )
    return findings
