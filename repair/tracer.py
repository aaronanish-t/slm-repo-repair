"""pytest plugin: which library functions each test calls, and whether it passed.

Loaded with `-p repair.tracer` by testing.run_tests. Writes JSON to the file
named by REPAIR_TRACE_OUT:

    {"tests": {"tests/test_x.py::test_y": {"outcome": "failed",
                                            "covered": ["minilib/x.py::f"],
                                            "message": "short traceback"}}}

Coverage is the set of library functions called during the test's setup
(fixtures) and body, recorded with sys.setprofile. That per-test call set is
what spectrum-based fault localisation needs.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

_TESTS: dict[str, dict] = {}
_ROOT = os.path.normcase(os.path.abspath(os.getcwd()))
_LIB = os.path.join(_ROOT, "minilib") + os.sep


def _entry(nodeid: str) -> dict:
    return _TESTS.setdefault(nodeid, {"outcome": "passed", "message": "", "covered": set()})


def _function_id(code) -> str | None:
    path = os.path.normcase(os.path.abspath(code.co_filename))
    if not path.startswith(_LIB):
        return None
    qualname = code.co_qualname.split(".<locals>")[0]     # a genexpr counts as its function
    if "<" in qualname:
        return None
    rel = Path(os.path.relpath(path, _ROOT)).as_posix()
    return f"{rel}::{qualname}"


def _traced(item):
    seen = _entry(item.nodeid)["covered"]
    cache: dict = {}

    def profile(frame, event, arg):
        if event == "call":
            code = frame.f_code
            if code not in cache:
                cache[code] = _function_id(code)
            if cache[code]:
                seen.add(cache[code])

    sys.setprofile(profile)
    try:
        yield
    finally:
        sys.setprofile(None)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_setup(item):
    yield from _traced(item)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    yield from _traced(item)


def pytest_runtest_logreport(report):
    if report.failed:
        entry = _entry(report.nodeid)
        entry["outcome"] = "failed"
        entry["message"] = (entry["message"] + "\n" + report.longreprtext).strip()


def pytest_sessionfinish(session):
    out = os.environ.get("REPAIR_TRACE_OUT")
    if out:
        tests = {k: {**v, "covered": sorted(v["covered"])} for k, v in _TESTS.items()}
        Path(out).write_text(json.dumps({"tests": tests}), encoding="utf-8")
