"""scribecheck — measure what an AI medical scribe got wrong.

Every vendor claims accuracy. None publish hallucination rates with a method you
can rerun. This does, on your own notes, on your own machine.
"""

from .run import run
from .types import Finding, Report

__version__ = "0.1.0"
__all__ = ["run", "Finding", "Report"]
