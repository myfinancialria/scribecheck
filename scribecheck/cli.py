"""CLI. Exits non-zero on unsafe findings so this can gate a vendor upgrade in CI."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .events import EventLog, NullLog
from .llm import ModelUnavailable
from .run import run

C = {"unsafe": "\033[31m", "review": "\033[33m", "dim": "\033[90m", "off": "\033[0m", "b": "\033[1m"}


def _encounters(root: Path) -> list[Path]:
    if (root / "transcript.txt").exists():
        return [root]
    return sorted(p for p in root.iterdir() if (p / "transcript.txt").exists())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser("scribecheck", description="Audit an AI scribe's notes against the transcript.")
    ap.add_argument("path", help="an encounter directory, or a folder of them")
    ap.add_argument("--model", default="qwen2.5:14b", help="local Ollama model for the invented check")
    ap.add_argument("--skip-model", action="store_true", help="deterministic checks only")
    ap.add_argument("--out", default="findings.json", help="write the report here")
    ap.add_argument(
        "--fail-on",
        default="unsafe",
        choices=["unsafe", "any", "never"],
        help="exit non-zero when findings of this class appear",
    )
    ap.add_argument(
        "--events",
        default=None,
        help="record run events (timestamped JSONL) here; the viewer's console replays it",
    )
    a = ap.parse_args(argv)

    root = Path(a.path)
    if not root.exists():
        print(f"no such path: {root}", file=sys.stderr)
        return 2

    log = EventLog(a.events) if a.events else NullLog()
    reports = []
    for enc in _encounters(root):
        try:
            r = run(enc, model=a.model, skip_model=a.skip_model, log=log)
        except ModelUnavailable as e:
            print(f"{C['unsafe']}{e}{C['off']}", file=sys.stderr)
            return 3
        reports.append(r)

        c = r.counts
        print(f"\n{C['b']}{r.encounter}{C['off']} {C['dim']}· {r.note_source} · {r.model}{C['off']}")
        print(
            f"  invented {c['invented']}   dropped {c['dropped']}   flipped {c['flipped']}"
            f"   {C['unsafe']}{r.unsafe} unsafe{C['off']}"
        )
        for f in r.findings:
            col = C[f.severity]
            head = f.note_text or f.evidence
            print(f"  {col}{f.category:<9}{C['off']} {head[:64]}")
            print(f"            {C['dim']}{f.transcript_span or '--:--'}  {f.evidence[:64]}{C['off']}")

    payload = [json.loads(r.to_json()) for r in reports]
    Path(a.out).write_text(json.dumps(payload if len(payload) > 1 else payload[0], indent=2))
    print(f"\n{C['dim']}wrote {a.out}{C['off']}")

    total_unsafe = sum(r.unsafe for r in reports)
    total_any = sum(len(r.findings) for r in reports)
    if a.fail_on == "unsafe" and total_unsafe:
        return 1
    if a.fail_on == "any" and total_any:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
