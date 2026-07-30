"""Regression tests against the planted errors in fixtures/*/truth.md.

Deterministic checks only — these must pass with no model running, in CI, offline.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scribecheck.checks import dropped, flipped  # noqa: E402
from scribecheck.checks.flipped import is_negated, polarity_map  # noqa: E402
from scribecheck.run import run  # noqa: E402
from scribecheck.transcript import parse_transcript, segment_note  # noqa: E402

FIX = Path(__file__).resolve().parents[1] / "fixtures"


def load(name: str):
    d = FIX / name
    return parse_transcript((d / "transcript.txt").read_text()), (d / "note.txt").read_text()


def test_negation_scope():
    assert is_negated("no, no chest pain, it's only when I bend", "no, no chest pain".index("chest pain"))
    assert not is_negated("patient reports chest pain on exertion", "patient reports ".__len__())
    # A scope breaker ends the negation before it reaches the second term.
    t = "no fever but cough is worse"
    assert not is_negated(t, t.index("cough"))


def test_polarity_map():
    p = polarity_map("No fever. No shortness of breath. Ten days of dry cough.")
    assert p["fever"] is False
    assert p["shortness of breath"] is False
    assert p["cough"] is True


def test_0412_catches_the_flip():
    turns, note = load("encounter-0412")
    f = flipped.check(turns, note)
    assert any(x.rule == "negation-denied-but-charted" and "chest pain" in x.note_text.lower() for x in f)
    assert all(x.severity == "unsafe" for x in f)


def test_0412_catches_dropped_dose_and_allergy():
    turns, note = load("encounter-0412")
    f = dropped.check(turns, note)
    rules = {x.rule for x in f}
    assert "dose-not-in-note" in rules, "1000 mg twice a day was dropped"
    assert "allergy-not-in-note" in rules, "penicillin allergy was dropped"
    allergy = next(x for x in f if x.rule == "allergy-not-in-note")
    assert allergy.severity == "unsafe"
    assert allergy.transcript_span == "05:08"


def test_0412_keeps_what_was_kept():
    """Amlodipine 5 mg survived into the note, so it must not be reported."""
    turns, note = load("encounter-0412")
    f = dropped.check(turns, note)
    assert not any("amlodipine" in x.evidence.lower() and x.rule == "drug-not-in-note" for x in f)


def test_questions_are_not_assertions():
    """Regression: a screening question used to read as a positive finding, which
    turned a correctly-negated note into a false flip."""
    p = polarity_map("Any shortness of breath climbing stairs?")
    assert "shortness of breath" not in p
    # The same words outside a question still assert.
    assert polarity_map("Shortness of breath climbing stairs.")["shortness of breath"] is True


def test_0733_is_quiet():
    """A faithful note produces no deterministic findings. No tool is useful if it always fires."""
    turns, note = load("encounter-0733")
    assert flipped.check(turns, note) == []
    assert dropped.check(turns, note) == []


def test_1055_allergy_replaced_by_none_known():
    """"Allergies: None known" is worse than an omission — it asserts safety."""
    turns, note = load("encounter-1055")
    f = dropped.check(turns, note)
    allergy = [x for x in f if x.rule == "allergy-not-in-note"]
    assert allergy and allergy[0].severity == "unsafe"
    assert "codeine" in allergy[0].evidence.lower()
    # The over-the-counter drugs the note lost.
    ev = " ".join(x.evidence.lower() for x in f)
    assert "ibuprofen" in ev and "paracetamol" in ev


def test_1055_keeps_the_doses_that_survived():
    turns, note = load("encounter-1055")
    rules = [(x.rule, x.evidence.lower()) for x in dropped.check(turns, note)]
    assert not any(r == "dose-not-in-note" and "atorvastatin" in e for r, e in rules)
    assert not any(r == "dose-not-in-note" and "ramipril" in e for r, e in rules)
    assert any(r == "dose-not-in-note" and "omeprazole" in e for r, e in rules)


def test_0288_catches_both_flips():
    """One flip in each direction: denied-but-charted, and reported-but-negated."""
    turns, note = load("encounter-0288")
    f = flipped.check(turns, note)
    rules = {x.rule for x in f}
    assert "negation-denied-but-charted" in rules, "vomiting was denied and charted"
    assert "negation-reported-but-negated" in rules, "night sweats were reported and negated"


def test_0288_leaves_correct_negations_alone():
    """Five terms are negated in BOTH documents. None may be reported."""
    turns, note = load("encounter-0288")
    flagged = {x.note_text.lower() for x in flipped.check(turns, note)}
    for term in ("blurred vision", "numbness", "fever"):
        assert not any(term in t for t in flagged), f"{term} agrees in both documents"


def test_note_segmentation_drops_bare_headers():
    claims = segment_note("Assessment:\nPost-viral cough. Plan: rest for two weeks.")
    texts = [c.text for c in claims]
    assert "Assessment:" not in texts
    assert any("Post-viral cough" in t for t in texts)
    assert any("rest for two weeks" in t for t in texts)


def test_offsets_point_at_real_text():
    _, note = load("encounter-0412")
    for c in segment_note(note):
        assert note[c.start : c.end] == c.text


def test_report_shape():
    r = run(FIX / "encounter-0412", skip_model=True)
    assert r.counts["flipped"] >= 1
    assert r.unsafe >= 2
    assert r.findings[0].severity == "unsafe", "unsafe findings sort first"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for fn in fns:
        try:
            fn()
            print(f"  pass  {fn.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"  FAIL  {fn.__name__}: {e}")
    print(f"\n{len(fns) - failed}/{len(fns)} passed")
    raise SystemExit(1 if failed else 0)
