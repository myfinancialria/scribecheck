"""Invented: claims in the note that the encounter never supports.

This is the half that needs a model, so it is also the half that has to prove
itself. Three things keep it honest:

1. It is posed as span SELECTION, not entailment. "Which line supports this?" is
   a retrieval task a 14B model can do; "is this entailed?" is not, and asking the
   hard question produced false alarms on claims that were plainly in the record.
2. The model must name a real transcript timestamp, and we verify it exists. A
   model that claims support it cannot locate has invented the claim.
3. Severity tracks the model's own confidence. Only a confident miss is `unsafe`,
   so `--fail-on unsafe` stays a gate you can leave switched on in CI.
"""

from __future__ import annotations

import json
import re

from ..llm import complete
from ..types import Claim, Finding, Turn

CONFIDENT = 0.8

PROMPT = """You are matching one line of a clinical note back to the transcript it came from.

TRANSCRIPT
{transcript}

NOTE SECTION: {section}
LINE FROM THE NOTE: "{claim}"

Which transcript timestamp supports this line? Answer with JSON only:
{{"span": "MM:SS", "confidence": 0.0-1.0}}

Rules:
- Pick the single timestamp whose content carries this information.
- Paraphrase counts. "No shortness of breath" is supported by "breathing is fine".
- Information split across nearby lines: pick the line with the key detail.
- A plan the clinician stated out loud supports the note's plan.
- Answer {{"span": "NONE", "confidence": 0.0-1.0}} ONLY when no line carries it at all.
- Do not explain. JSON only.

Examples:
line "Patient denies fever" with `00:33 patient: No fever.` -> {{"span": "00:33", "confidence": 0.95}}
line "Family history of asthma" with no such line -> {{"span": "NONE", "confidence": 0.9}}"""

_TS = re.compile(r"\d{2}:\d{2}(?::\d{2})?")


def _parse(raw: str) -> tuple[str | None, float]:
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None, 0.5
    try:
        d = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None, 0.5
    span = d.get("span")
    conf = d.get("confidence", 0.7)
    conf = min(1.0, max(0.0, float(conf))) if isinstance(conf, (int, float)) else 0.7
    if not isinstance(span, str):
        return None, conf
    ts = _TS.search(span)  # tolerate "at 04:19" and similar drift
    return (ts.group(0) if ts else None), conf


def _section_of(note: str, claim: Claim) -> str:
    """The nearest `Header:` above the claim. A fragment like "Amlodipine 5 mg daily"
    is unreadable without knowing it sits under Medications."""
    heads = list(re.finditer(r"^([A-Z][A-Za-z /]+):", note, re.M))
    prior = [h for h in heads if h.start() <= claim.start]
    return prior[-1].group(1) if prior else "General"


def check(
    turns: list[Turn],
    claims: list[Claim],
    model: str,
    transcript: str,
    note: str,
    log=None,
    encounter: str = "",
) -> list[Finding]:
    valid = {t.span_id for t in turns}
    by_span = {t.span_id: t.text for t in turns}
    findings: list[Finding] = []

    for i, claim in enumerate(claims):
        section = _section_of(note, claim)
        prompt = PROMPT.format(transcript=transcript, claim=claim.text, section=section)
        span, conf = _parse(complete(prompt, model))
        if log:
            log.emit(
                "model_call",
                encounter=encounter,
                claim=claim.text,
                i=i + 1,
                n=len(claims),
                span=span if span in valid else None,
                supported=bool(span and span in valid),
                confidence=conf,
            )

        if span and span in valid:
            continue  # located in the record — nothing to report

        rule = "no-supporting-span" if span else "unsupported-claim"
        findings.append(
            Finding(
                category="invented",
                severity="unsafe" if conf >= CONFIDENT else "review",
                detector=model,
                note_span=(claim.start, claim.end),
                note_text=claim.text,
                transcript_span=None,
                evidence=by_span.get(span or "", "No supporting span in transcript"),
                confidence=round(conf, 2),
                rule=rule,
            )
        )
    return findings
