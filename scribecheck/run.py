"""Orchestration: transcript + note in, Report out."""

from __future__ import annotations

from pathlib import Path

from .checks import dropped, flipped, invented
from .llm import ModelUnavailable, available
from .transcript import parse_transcript, segment_note, transcript_text
from .types import Report

ORDER = {"unsafe": 0, "review": 1}


def run(encounter_dir: str | Path, model: str = "qwen2.5:14b", skip_model: bool = False) -> Report:
    d = Path(encounter_dir)
    turns = parse_transcript((d / "transcript.txt").read_text())
    note = (d / "note.txt").read_text()

    report = Report(
        encounter=d.name,
        note_source=(d / "scribe.txt").read_text().strip() if (d / "scribe.txt").exists() else "unknown",
        model=model if not skip_model else "deterministic-only",
    )

    # Deterministic first so a model outage still produces half a report.
    report.findings += flipped.check(turns, note)
    report.findings += dropped.check(turns, note)

    if not skip_model:
        if not available(model):
            raise ModelUnavailable(
                f"model '{model}' not found on the local Ollama. "
                f"Pull it, or rerun with --skip-model for the deterministic checks only."
            )
        guessed = invented.check(turns, segment_note(note), model, transcript_text(turns), note)
        # A flipped span is already reported with a deterministic rule and an exact
        # transcript line. Reporting the same words again as "invented" is noise, and
        # the weaker of the two labels would be the one the model produced.
        covered = [f.note_span for f in report.findings if f.category == "flipped" and f.note_span]
        report.findings += [
            f
            for f in guessed
            if not any(f.note_span and s[0] < f.note_span[1] and f.note_span[0] < s[1] for s in covered)
        ]

    report.findings.sort(key=lambda f: (ORDER[f.severity], f.category, f.transcript_span or ""))
    return report
