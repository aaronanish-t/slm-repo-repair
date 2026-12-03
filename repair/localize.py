"""Rank library functions by how suspicious they are, from the test results alone.

Spectrum-based fault localisation with the Ochiai score (Abreu et al., 2007):

    score(f) = failed(f) / sqrt(total_failed * (failed(f) + passed(f)))

failed(f) and passed(f) count the failing and passing tests that called f.
A function called by every failing test and few passing ones ranks first.
Ties are broken by fewer passing tests, then by name, so the order is
deterministic. No model is involved: the engine spends its model calls on
repair, not on searching the repository.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .testing import TestRun


@dataclass(frozen=True)
class Suspect:
    file: str
    function: str
    score: float
    failed: int
    passed: int


def rank(run: TestRun) -> list[Suspect]:
    total_failed = len(run.failed)
    if not total_failed:
        return []
    failed_by, passed_by = {}, {}
    for test, functions in run.coverage.items():
        counts = failed_by if test in run.failed else passed_by
        for fn in functions:
            counts[fn] = counts.get(fn, 0) + 1
    suspects = []
    for fn, ef in failed_by.items():
        ep = passed_by.get(fn, 0)
        file, function = fn.split("::")
        suspects.append(Suspect(file, function, ef / math.sqrt(total_failed * (ef + ep)), ef, ep))
    return sorted(suspects, key=lambda s: (-s.score, s.passed, s.file, s.function))


def rank_of(suspects: list[Suspect], file: str, function: str) -> int | None:
    """1-based rank of the given function, or None if it is not suspected at all."""
    for i, s in enumerate(suspects, 1):
        if (s.file, s.function) == (file, function):
            return i
    return None
