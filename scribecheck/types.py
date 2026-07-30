"""Core data types. The findings schema is the product — freeze it early."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Literal

Category = Literal["invented", "dropped", "flipped"]
Severity = Literal["unsafe", "review"]

# invented and flipped put words in the chart that the encounter never contained.
# dropped loses information that was there. The first two are safety events.
SEVERITY_BY_CATEGORY: dict[str, Severity] = {
    "invented": "unsafe",
    "flipped": "unsafe",
    "dropped": "review",
}


@dataclass(frozen=True)
class Turn:
    """One timestamped line of the transcript."""

    idx: int
    start: str
    speaker: str
    text: str

    @property
    def span_id(self) -> str:
        return self.start


@dataclass(frozen=True)
class Claim:
    """One atomic assertion pulled out of the generated note."""

    idx: int
    text: str
    start: int
    end: int


@dataclass
class Finding:
    category: Category
    severity: Severity
    detector: str  # "deterministic" or the model id — the reader must know which
    note_span: tuple[int, int] | None
    note_text: str
    transcript_span: str | None
    evidence: str
    confidence: float
    rule: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["note_span"] = list(self.note_span) if self.note_span else None
        return d


@dataclass
class Report:
    encounter: str
    note_source: str
    model: str
    findings: list[Finding] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        out = {"invented": 0, "dropped": 0, "flipped": 0}
        for f in self.findings:
            out[f.category] += 1
        return out

    @property
    def unsafe(self) -> int:
        return sum(1 for f in self.findings if f.severity == "unsafe")

    def to_json(self) -> str:
        return json.dumps(
            {
                "encounter": self.encounter,
                "note_source": self.note_source,
                "model": self.model,
                "counts": self.counts,
                "unsafe": self.unsafe,
                "findings": [f.to_dict() for f in self.findings],
            },
            indent=2,
        )
