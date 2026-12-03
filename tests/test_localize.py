import math

from repair.localize import rank, rank_of
from repair.testing import TestRun


def test_ochiai_ranks_the_function_only_failing_tests_share():
    run = TestRun(
        passed=["t3", "t4"], failed=["t1", "t2"],
        coverage={"t1": ["m.py::helper", "m.py::bug"], "t2": ["m.py::bug", "m.py::api"],
                  "t3": ["m.py::helper", "m.py::api"], "t4": ["m.py::helper"]},
    )
    suspects = rank(run)
    assert [s.function for s in suspects] == ["bug", "api", "helper"]
    assert suspects[0].score == 1.0
    assert math.isclose(suspects[1].score, 1 / math.sqrt(2 * 2))
    assert rank_of(suspects, "m.py", "helper") == 3
    assert rank_of(suspects, "m.py", "never_called") is None


def test_no_failures_means_no_suspects():
    assert rank(TestRun(passed=["t"], coverage={"t": ["m.py::f"]})) == []
