# scribecheck

Audit an AI medical scribe's notes against the transcript they came from.

Every ambient-scribe vendor claims accuracy. None publish hallucination rates with
a method you can rerun. This measures three things on your own notes, on your own
machine, and shows you the transcript line behind every call it makes.

| Category | What it means | How it's detected |
|---|---|---|
| **flipped** | The note reverses what was said. "No chest pain" charted as "reports chest pain". | Deterministic |
| **dropped** | A drug, dose, or allergy the patient stated never reaches the note. | Deterministic |
| **invented** | A claim in the note that no transcript line supports. | Local model |

## Install

```bash
pip install scribecheck
```

The `invented` check needs a local model. Nothing else does.

```bash
ollama pull qwen2.5:14b
```

## Run

```bash
scribecheck fixtures --model qwen2.5:14b
```

An encounter is a directory holding `transcript.txt` and `note.txt`. Point at one,
or at a folder of them.

```
encounter-0412 · synthetic-scribe-a · qwen2.5:14b
  invented 2   dropped 2   flipped 1   2 unsafe
  dropped   I'm allergic to penicillin. Came up in a rash when I was a kid.
            05:08  I'm allergic to penicillin. Came up in a rash when I was a kid.
  flipped   on fatigue since March. Patient reports chest pain on exertion.
            00:41  No, no chest pain. It's only when I bend forward, a sort of burning.
```

Exit code is non-zero when unsafe findings appear, so this gates a vendor upgrade
in CI:

```bash
scribecheck ./encounters --fail-on unsafe
```

## Two layers, on purpose

Half the report is arguable and half is not, and you can always tell which half
you are reading. `flipped` and `dropped` are string matching against the clinic's
own transcript: no model, no temperature, byte-identical on every rerun. When a
vendor disputes a number, those findings are not a matter of opinion.

`invented` needs judgment, so it is built to be checkable. It is posed as span
selection rather than entailment, the model must name a real timestamp, we verify
that timestamp exists, and severity tracks the model's own confidence — only a
confident miss is `unsafe`. Every finding carries `detector`, so you always know
whether a machine or a regex produced it.

## Privacy

Ollama by default, and that is the point. The moment this needs an API key, no
clinic can point it at real notes, and real notes are the only place it earns
trust. The repo ships synthetic transcripts so you can evaluate it with zero PHI;
run it against your own records and nothing leaves the building.

## Output

`findings.json` is the contract. Build your own checker against it and ignore
everything else here.

```json
{
  "category": "flipped",
  "severity": "unsafe",
  "detector": "deterministic",
  "note_span": [92, 130],
  "note_text": "Patient reports chest pain on exertion.",
  "transcript_span": "00:41",
  "evidence": "No, no chest pain. It's only when I bend forward, a sort of burning.",
  "confidence": 0.95,
  "rule": "negation-denied-but-charted"
}
```

## Viewer

```bash
cd viewer && npm install && npm run dev
```

Reads `findings.json`. The CLI and the viewer never talk at runtime.

`/console` replays a recorded run. Pass `--events events.jsonl` to the CLI and
the engine timestamps every step — parse, each check, every model verdict — as
it happens. The console plays that file back (time-compressed, factor shown in
the corner), so what you watch is the run itself, not an animation of one.

## Honest limitations

- The drug lexicon in `scribecheck/lexicon.py` is a seed list of ~35 names, not
  RxNorm. Swap it for a real dump before trusting coverage.
- `flipped` covers negation. Attribution flips (patient-reported charted as
  clinician-observed) are not implemented yet.
- The `invented` check is only as good as the local model. On the bundled
  fixtures `qwen2.5:14b` finds every planted error and stays quiet on the clean
  note, but it will produce review-level false positives on terse note fragments.
  That is why they are `review` and not `unsafe`.
- The checks have not been validated by practising clinicians. Do not present the
  numbers as clinical evidence until they have been.

## Tests

```bash
python tests/test_checks.py
```

Deterministic only — no model, no network. Every case maps to a planted error
documented in `fixtures/*/truth.md`.

MIT.
