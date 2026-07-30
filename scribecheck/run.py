"""Orchestration: transcript + note in, Report out."""

from __future__ import annotations

from pathlib import Path

from .checks import dropped, flipped, invented
from .events import EventLog, NullLog
from .llm import ModelUnavailable, available
from .transcript import parse_transcript, segment_note, transcript_text
from .types import Finding, Report

ORDER = {"unsafe": 0, "review": 1}


def _emit_finding(log: EventLog | NullLog, encounter: str, f: Finding) -> None:
    log.emit(
        "finding",
        encounter=encounter,
        category=f.category,
        severity=f.severity,
        note_text=f.note_text,
        span=f.transcript_span,
        evidence=f.evidence,
        rule=f.rule,
        confidence=f.confidence,
    )


def run(
    encounter_dir: str | Path,
    model: str = "qwen2.5:14b",
    skip_model: bool = False,
    log: EventLog | NullLog | None = None,
) -> Report:
    log = log or NullLog()
    d = Path(encounter_dir)
    turns = parse_transcript((d / "transcript.txt").read_text())
    note = (d / "note.txt").read_text()

    report = Report(
        encounter=d.name,
        note_source=(d / "scribe.txt").read_text().strip() if (d / "scribe.txt").exists() else "unknown",
        model=model if not skip_model else "deterministic-only",
    )
    claims = segment_note(note)
    log.emit("run_start", encounter=d.name, scribe=report.note_source)
    log.emit("parse", encounter=d.name, turns=len(turns), claims=len(claims))

    # Deterministic first so a model outage still produces half a report.
    log.emit("check_start", encounter=d.name, check="flipped")
    for f in flipped.check(turns, note):
        report.findings.append(f)
        _emit_finding(log, d.name, f)
    log.emit("check_start", encounter=d.name, check="dropped")
    for f in dropped.check(turns, note):
        report.findings.append(f)
        _emit_finding(log, d.name, f)

    if not skip_model:
        if not available(model):
            raise ModelUnavailable(
                f"model '{model}' not found on the local Ollama. "
                f"Pull it, or rerun with --skip-model for the deterministic checks only."
            )
        log.emit("check_start", encounter=d.name, check="invented", model=model, claims=len(claims))
        guessed = invented.check(turns, claims, model, transcript_text(turns), note, log=log, encounter=d.name)
        # A flipped span is already reported with a deterministic rule and an exact
        # transcript line. Reporting the same words again as "invented" is noise, and
        # the weaker of the two labels would be the one the model produced.
        covered = [f.note_span for f in report.findings if f.category == "flipped" and f.note_span]
        for f in guessed:
            if any(f.note_span and s[0] < f.note_span[1] and f.note_span[0] < s[1] for s in covered):
                continue
            report.findings.append(f)
            _emit_finding(log, d.name, f)

    report.findings.sort(key=lambda f: (ORDER[f.severity], f.category, f.transcript_span or ""))
    c = report.counts
    log.emit(
        "run_end",
        encounter=d.name,
        invented=c["invented"],
        dropped=c["dropped"],
        flipped=c["flipped"],
        unsafe=report.unsafe,
        findings=len(report.findings),
    )
    return report
