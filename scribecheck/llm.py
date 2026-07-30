"""Local model client.

Ollama by default and on purpose: the moment this needs an API key, no clinic can
point it at real notes, and real notes are the only place the tool earns trust.
Temperature 0 and a content-hash cache so a rerun on unchanged input is free and
returns the same answer.
"""

from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

OLLAMA = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
CACHE = Path(os.environ.get("SCRIBECHECK_CACHE", Path.home() / ".cache" / "scribecheck"))


class ModelUnavailable(RuntimeError):
    pass


def _key(model: str, prompt: str) -> str:
    return hashlib.sha256(f"{model}\x00{prompt}".encode()).hexdigest()[:32]


def complete(prompt: str, model: str, timeout: int = 120) -> str:
    CACHE.mkdir(parents=True, exist_ok=True)
    cached = CACHE / f"{_key(model, prompt)}.txt"
    if cached.exists():
        return cached.read_text()

    body = json.dumps(
        {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0, "seed": 7, "num_predict": 256},
        }
    ).encode()
    req = urllib.request.Request(
        f"{OLLAMA}/api/generate", data=body, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.loads(r.read())["response"].strip()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ModelUnavailable(f"{OLLAMA} unreachable: {e}") from e

    cached.write_text(out)
    return out


def available(model: str) -> bool:
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=5) as r:
            names = [m["name"] for m in json.loads(r.read()).get("models", [])]
    except Exception:
        return False
    return any(n == model or n.startswith(model.split(":")[0]) for n in names)
