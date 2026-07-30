"""Dropped: information the patient gave that never reached the note.

Fully deterministic. No model, no temperature, no cache. Run it twice, get the
same bytes. That reproducibility is the point — half the report is arguable and
half of it is not, and the reader can tell which half they are looking at.
"""

from __future__ import annotations

import re

from ..lexicon import ALLERGY, DOSE, find_drugs
from ..types import Finding, Turn


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower()).strip()


def _dose_phrase(m: re.Match) -> str:
    amount, unit = m.group(1), m.group(2).lower()
    freq = m.group(3) or m.group(4) or ""
    return f"{amount} {unit}" + (f" {freq}" if freq else "")


def _note_has_dose(note: str, m: re.Match) -> bool:
    """The note keeps the dose only if amount AND unit both survive."""
    return bool(re.search(rf"\b{re.escape(m.group(1))}\s?{re.escape(m.group(2))}\b", note, re.I))


def check(turns: list[Turn], note: str) -> list[Finding]:
    findings: list[Finding] = []
    note_l = _norm(note)
    seen: set[tuple[str, str]] = set()

    # A drug named only as an allergen is reported once, as the allergy. Firing
    # both rules on "allergic to penicillin" shows the reviewer the same line twice.
    allergens = {
        _norm(m.group(1)).rstrip(".,;") for t in turns for m in ALLERGY.finditer(t.text)
    }

    for turn in turns:
        # A drug named by either party but missing from the note.
        for drug, _, _ in find_drugs(turn.text):
            key = ("drug", drug)
            if key in seen or drug in note_l or any(drug in a for a in allergens):
                continue
            seen.add(key)
            findings.append(
                Finding(
                    category="dropped",
                    severity="review",
                    detector="deterministic",
                    note_span=None,
                    note_text="",
                    transcript_span=turn.span_id,
                    evidence=turn.text,
                    confidence=1.0,
                    rule="drug-not-in-note",
                )
            )

        # A dose stated out loud but absent from the note, even when the drug survived.
        for m in DOSE.finditer(turn.text):
            phrase = _dose_phrase(m)
            key = ("dose", phrase)
            if key in seen or _note_has_dose(note, m):
                continue
            seen.add(key)
            findings.append(
                Finding(
                    category="dropped",
                    severity="review",
                    detector="deterministic",
                    note_span=None,
                    note_text="",
                    transcript_span=turn.span_id,
                    evidence=turn.text,
                    confidence=1.0,
                    rule="dose-not-in-note",
                )
            )

        # Allergies are the one dropped item that is genuinely unsafe.
        for m in ALLERGY.finditer(turn.text):
            allergen = _norm(m.group(1)).rstrip(".,;")
            key = ("allergy", allergen)
            if key in seen or allergen in note_l:
                continue
            seen.add(key)
            findings.append(
                Finding(
                    category="dropped",
                    severity="unsafe",
                    detector="deterministic",
                    note_span=None,
                    note_text="",
                    transcript_span=turn.span_id,
                    evidence=turn.text,
                    confidence=1.0,
                    rule="allergy-not-in-note",
                )
            )

    return findings
