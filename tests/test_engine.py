"""End-to-end engine runs on the real benchmark library, with a scripted fake model."""

import pytest

from repair.engine import STRATEGIES, build_prompt, solve
from repair.llm import Reply
from repair.mutate import find_mutations
from repair.patch import function_source
from repair.paths import LIBRARY

FILE = "minilib/dates.py"
SOURCE = (LIBRARY / FILE).read_text(encoding="utf-8")
FIXED = function_source(SOURCE, "is_leap_year")
WRONG = "def is_leap_year(year):\n    return year % 4 == 0\n"


def leap_task():
    m = next(m for m in find_mutations(SOURCE, FILE) if m.function == "is_leap_year" and m.operator == "cmp")
    return {**m.__dict__, "id": "leap-cmp", "failing_tests": []}


class Scripted:
    """Returns the given code blocks in turn and records every prompt."""

    def __init__(self, *codes):
        self.codes, self.prompts, self.temperatures = list(codes), [], []

    def __call__(self, system, prompt, temperature=0.0, seed=0):
        self.prompts.append(prompt)
        self.temperatures.append(temperature)
        code = self.codes.pop(0) if self.codes else WRONG
        return Reply(f"Bug: test.\n```python\n{code}```", 100, 20, 0.01)


def test_single_solves_with_the_right_fix_and_counts_exact_restore():
    out = solve(leap_task(), STRATEGIES["single"], Scripted(FIXED))
    assert out["solved"] and out["exact"] and out["llm_calls"] == 1
    assert out["localisation_rank"] == 1
    assert out["attempts"][0]["diagnosis"] == "Bug: test."


def test_unchanged_answer_is_detected():
    task = leap_task()
    buggy_src = SOURCE[:task["start"]] + task["new"] + SOURCE[task["end"]:]
    out = solve(task, STRATEGIES["single"], Scripted(function_source(buggy_src, "is_leap_year")))
    assert not out["solved"] and out["attempts"][0]["status"] == "unchanged"


def test_loop_feeds_back_results_and_retry_does_not():
    loop_llm, retry_llm = Scripted(WRONG, FIXED), Scripted(WRONG, FIXED)
    loop = solve(leap_task(), STRATEGIES["loop"], loop_llm)
    retry = solve(leap_task(), STRATEGIES["retry"], retry_llm)
    assert loop["solved"] and loop["solved_at"] == 2 and loop["attempts"][0]["status"] == "tests_fail"
    assert "Attempt 1 to fix" in loop_llm.prompts[1] and "still fail" in loop_llm.prompts[1]
    assert "Attempt 1" not in retry_llm.prompts[1]
    assert retry_llm.prompts[0] == retry_llm.prompts[1]          # same prompt, resampled
    assert retry_llm.temperatures == [0.0, 0.7] and loop_llm.temperatures == [0.0, 0.0]


def test_loop_sampled_has_feedback_and_retrys_temperatures():
    llm = Scripted(WRONG, FIXED)
    out = solve(leap_task(), STRATEGIES["loop_sampled"], llm)
    assert out["solved"] and "Attempt 1 to fix" in llm.prompts[1]
    assert llm.temperatures == [0.0, 0.7]


def test_loop_moves_to_the_next_suspect_after_two_failures():
    llm = Scripted(WRONG, WRONG, "def days_in_month(year, month):\n    return 30\n")
    out = solve(leap_task(), STRATEGIES["loop"], llm)
    targets = [a["function"] for a in out["attempts"]]
    assert targets[:2] == ["is_leap_year", "is_leap_year"] and targets[2] != "is_leap_year"
    assert "Earlier attempts changed `is_leap_year`" in llm.prompts[2]
    assert not out["solved"] and out["llm_calls"] == 4


def test_bad_reply_is_a_failed_attempt_not_a_crash():
    out = solve(leap_task(), STRATEGIES["single"], Scripted("def something_else():\n    pass\n"))
    assert out["attempts"][0]["status"] == "bad_patch" and not out["solved"]


def test_oracle_targets_the_true_function():
    out = solve(leap_task(), STRATEGIES["oracle"], Scripted(FIXED))
    assert out["attempts"][0]["function"] == "is_leap_year" and out["solved"]


def test_prompt_contains_failure_test_and_code():
    p = build_prompt("m.py", "f", "def f():\n    pass", "1 of 2 tests fail.", "def test_f(): ...", [], [])
    assert "1 of 2 tests fail." in p and "def test_f" in p and "`f` from m.py" in p
    assert p.endswith("Fix the bug in `f`.")


@pytest.mark.parametrize("name", sorted(STRATEGIES))
def test_strategies_are_well_formed(name):
    s = STRATEGIES[name]
    assert s.budget >= s.per_target >= 1
