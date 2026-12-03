"""Run the library's tests in an isolated copy and collect per-test results."""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .paths import ROOT

IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.pyc")


@dataclass
class TestRun:
    __test__ = False   # not a pytest test class

    passed: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    coverage: dict[str, list[str]] = field(default_factory=dict)    # test id -> functions it called
    messages: dict[str, str] = field(default_factory=dict)          # failing test id -> short traceback
    timed_out: bool = False
    error: str = ""                                                 # collection or import failure
    seconds: float = 0.0

    @property
    def ok(self) -> bool:
        return not self.failed and not self.timed_out and not self.error and bool(self.passed)

    def summary(self, max_tests: int = 2, max_chars: int = 1200) -> str:
        """Short failure report for a prompt."""
        if self.timed_out:
            return "The test run timed out (probably an infinite loop)."
        if self.error:
            return self.error[-max_chars:]
        parts = [f"{len(self.failed)} of {len(self.failed) + len(self.passed)} tests fail."]
        for test in self.failed[:max_tests]:
            parts.append(f"FAILED {test}\n{self.messages.get(test, '')[-max_chars:]}")
        return "\n\n".join(parts)


@contextlib.contextmanager
def workspace(library: Path):
    """A throwaway copy of the library, deleted afterwards."""
    tmp = Path(tempfile.mkdtemp(prefix="repair-"))
    try:
        work = tmp / "repo"
        shutil.copytree(library, work, ignore=IGNORE)
        yield work
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_tests(work: Path, timeout: float = 30.0) -> TestRun:
    import time

    trace = work / ".trace.json"
    trace.unlink(missing_ok=True)
    env = {**os.environ, "PYTHONPATH": str(ROOT), "REPAIR_TRACE_OUT": str(trace),
           "PYTHONDONTWRITEBYTECODE": "1"}   # same-size edits must never load a stale .pyc
    cmd = [sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider", "-p", "repair.tracer"]
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return TestRun(timed_out=True, seconds=time.time() - t0)
    run = TestRun(seconds=round(time.time() - t0, 2))
    if not trace.exists() or proc.returncode in (2, 3, 4):   # interrupted, internal or usage error
        run.error = (proc.stdout + proc.stderr)[-2000:] or "pytest produced no results"
        return run
    tests = json.loads(trace.read_text(encoding="utf-8"))["tests"]
    if not tests:   # e.g. a syntax error stops collection
        run.error = (proc.stdout + proc.stderr)[-2000:]
        return run
    for test_id, entry in sorted(tests.items()):
        run.coverage[test_id] = entry.get("covered", [])
        if entry["outcome"] == "failed":
            run.failed.append(test_id)
            run.messages[test_id] = entry["message"]
        else:
            run.passed.append(test_id)
    return run
