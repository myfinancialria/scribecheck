"""Run event log.

Every step of a run appends one timestamped JSONL line. The viewer's console page
replays this file — so what you watch is the recorded run itself, not an
animation of what a run might look like.
"""

from __future__ import annotations

import json
import time
from pathlib import Path


class EventLog:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.write_text("")
        self._t0 = time.monotonic()

    def emit(self, kind: str, **data) -> None:
        line = {"t": round((time.monotonic() - self._t0) * 1000), "kind": kind, **data}
        with self.path.open("a") as f:
            f.write(json.dumps(line) + "\n")


class NullLog:
    """No-op stand-in so call sites never need an `if log:` dance."""

    def emit(self, kind: str, **data) -> None:  # noqa: ARG002
        return
