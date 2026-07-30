"""Seed clinical lexicon.

Deliberately small and readable. Swap `DRUGS` for an RxNorm dump when you need
coverage — every function here takes the set as an argument so nothing is hardcoded
into the check logic.
"""

from __future__ import annotations

import re

DRUGS: set[str] = {
    "metformin", "amlodipine", "atorvastatin", "lisinopril", "ramipril",
    "aspirin", "clopidogrel", "warfarin", "apixaban", "insulin",
    "levothyroxine", "omeprazole", "pantoprazole", "salbutamol", "albuterol",
    "prednisolone", "prednisone", "ibuprofen", "paracetamol", "acetaminophen",
    "amoxicillin", "azithromycin", "sertraline", "fluoxetine", "gabapentin",
    "furosemide", "spironolactone", "losartan", "telmisartan", "rosuvastatin",
    "glimepiride", "sitagliptin", "empagliflozin", "penicillin", "codeine",
}

# Anything that flips the polarity of a clinical term downstream of the cue.
NEGATION_CUES: set[str] = {
    "no", "not", "never", "denies", "denied", "without", "negative for",
    "ruled out", "free of", "absent",
}

# Cues that end the scope of a negation ("no chest pain but shortness of breath").
SCOPE_BREAKERS: set[str] = {"but", "however", "although", "though", "except", "aside from"}

DOSE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s?(mg|mcg|g|ml|iu|units?)\b(?:\s+(once|twice|thrice|three times|four times)"
    r"\s+(?:a|per)\s+day|\s+(daily|nightly|weekly|bd|od|tds|qhs))?",
    re.I,
)

ALLERGY = re.compile(r"\ballergic to\s+([a-z][a-z\- ]{2,30})", re.I)

# Symptoms/findings worth polarity-checking. Multi-word entries are matched first.
CLINICAL_TERMS: list[str] = [
    "chest pain", "shortness of breath", "abdominal pain", "family history of diabetes",
    "blurred vision", "weight loss", "night sweats", "leg swelling", "blood in stool",
    "palpitations", "dizziness", "headache", "fever", "cough", "nausea", "vomiting",
    "numbness", "tingling", "rash", "fatigue",
]


def find_terms(text: str, terms: list[str] = CLINICAL_TERMS) -> list[tuple[str, int, int]]:
    """Locate clinical terms, longest first so 'chest pain' beats a bare substring."""
    hits: list[tuple[str, int, int]] = []
    lowered = text.lower()
    for term in sorted(terms, key=len, reverse=True):
        for m in re.finditer(rf"\b{re.escape(term)}\b", lowered):
            if any(s < m.start() < e or s < m.end() < e for _, s, e in hits):
                continue
            hits.append((term, m.start(), m.end()))
    return sorted(hits, key=lambda h: h[1])


def find_drugs(text: str, drugs: set[str] = DRUGS) -> list[tuple[str, int, int]]:
    hits: list[tuple[str, int, int]] = []
    lowered = text.lower()
    for drug in drugs:
        for m in re.finditer(rf"\b{re.escape(drug)}\b", lowered):
            hits.append((drug, m.start(), m.end()))
    return sorted(hits, key=lambda h: h[1])
