"""The repair engine: localise, ask the model for a fix, run the tests, repeat.

One task = the library with one injected bug. The engine sees only what a
developer would: the failing tests and the code. It never sees the task's
answer, except in the `oracle` strategy, which is there to measure how much
is lost to localisation.

Strategies (all use the same prompt and the same localiser):

    single  one model call on the most suspicious function
    retry   up to 4 calls: 2 on the top suspect, then 2 on the next one;
            the second call on a suspect samples at temperature 0.7.
            No feedback: every call sees the original failure only.
    loop    the same 4-call schedule, but each call also sees what earlier
            attempts changed and how the tests responded (test feedback);
            every call is greedy.
    loop_sampled
            loop with retry's temperature schedule (0.7 on the second call
            on a suspect).
    oracle  one call on the function that really contains the bug.

retry, loop and loop_sampled make the same number of calls on the same
functions. retry and loop differ in two ways (feedback, and sampling on the
second call); loop_sampled vs retry differs only in feedback, and loop_sampled
vs loop only in sampling.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from .localize import rank, rank_of
from .mutate import Mutation
from .patch import PatchError, extract_function, function_source, replace_function, same_code
from .paths import LIBRARY
from .testing import TestRun, run_tests, workspace

SYSTEM = (
    "You fix bugs in Python code. First write one line that starts with 'Bug:' and says what is wrong. "
    "Then write the complete corrected function in one ```python code block. "
    "Make the smallest change that fixes the bug, and keep the function's name and signature."
)
MAX_CODE_CHARS = 3000


@dataclass(frozen=True)
class Strategy:
    name: str
    budget: int                      # model calls per task
    per_target: int                  # calls on one function before moving to the next suspect
    feedback: bool                   # show earlier attempts and their test results
    retry_temperature: float = 0.0   # temperature for later calls on the same function
    oracle: bool = False             # repair the known buggy function


STRATEGIES = {
    "single": Strategy("single", budget=1, per_target=1, feedback=False),
    "retry": Strategy("retry", budget=4, per_target=2, feedback=False, retry_temperature=0.7),
    "loop": Strategy("loop", budget=4, per_target=2, feedback=True),
    "loop_sampled": Strategy("loop_sampled", budget=4, per_target=2, feedback=True, retry_temperature=0.7),
    "oracle": Strategy("oracle", budget=1, per_target=1, feedback=False, oracle=True),
}


def failing_test_source(work: Path, test_id: str) -> str:
    """Source of the test function behind a pytest node id like tests/test_x.py::test_y[param]."""
    file, name = test_id.split("::")[:2]
    name = name.split("[")[0]
    try:
        return function_source((work / file).read_text(encoding="utf-8"), name)
    except (KeyError, OSError):
        return ""


def build_prompt(file: str, function: str, code: str, failure: str, test_code: str,
                 history: list[dict], ruled_out: list[str]) -> str:
    parts = ["Running the tests of a Python repository gives these failures:", failure.strip()]
    if test_code:
        parts += ["One of the failing tests:", f"```python\n{test_code.rstrip()}\n```"]
    if ruled_out:
        parts.append("Earlier attempts changed " + ", ".join(f"`{f}`" for f in ruled_out)
                     + " and the tests still failed, so the bug is probably not there.")
    parts += [f"The function most likely to contain the bug, `{function}` from {file}:",
              f"```python\n{code.rstrip()}\n```"]
    for i, h in enumerate(history, 1):
        parts.append(f"Attempt {i} to fix `{function}`:")
        if h.get("code"):
            parts.append(f"```python\n{h['code'].rstrip()}\n```")
        parts.append(f"Result: {h['result']}")
    if history:
        parts.append("That did not work. Look at the test results again and try a different fix.")
    parts.append(f"Fix the bug in `{function}`.")
    return "\n\n".join(parts)


def _diagnosis(text: str) -> str:
    for line in text.splitlines():
        if line.strip().lower().startswith("bug:"):
            return line.strip()[:300]
    return ""


def solve(task: dict, strategy: Strategy, llm, library: Path = LIBRARY, timeout: float = 30.0) -> dict:
    """Run one strategy on one task. Returns a JSON-ready trace."""
    t_start = time.time()
    mutation = Mutation(**{k: task[k] for k in Mutation.__dataclass_fields__})
    with workspace(library) as work:
        pristine = {task["file"]: mutation.apply((library / task["file"]).read_text(encoding="utf-8"))}
        (work / task["file"]).write_text(pristine[task["file"]], encoding="utf-8")
        first = run_tests(work, timeout)
        if not first.failed:
            raise RuntimeError(f"{task['id']}: the injected bug no longer makes a test fail")
        suspects = rank(first)
        targets = ([(task["file"], task["function"])] if strategy.oracle
                   else [(s.file, s.function) for s in suspects])
        failing_test = failing_test_source(work, first.failed[0])

        attempts, history, ruled_out = [], [], []
        solved, exact = False, False
        for k in range(strategy.budget):
            index, j = divmod(k, strategy.per_target)
            if index >= len(targets):
                break
            file, function = targets[index]
            if j == 0 and k > 0:
                ruled_out.append(targets[index - 1][1])
                history = []
            if file not in pristine:
                pristine[file] = (work / file).read_text(encoding="utf-8")
            source = pristine[file]
            code = function_source(source, function)
            prompt = build_prompt(file, function, code, first.summary(), failing_test,
                                  history if strategy.feedback else [],
                                  ruled_out if strategy.feedback else [])
            temperature = 0.0 if j == 0 else strategy.retry_temperature
            reply = llm(SYSTEM, prompt, temperature=temperature, seed=k)
            attempt = {"k": k + 1, "file": file, "function": function, "temperature": temperature,
                       "prompt_tokens": reply.prompt_tokens, "output_tokens": reply.output_tokens,
                       "llm_seconds": reply.seconds, "diagnosis": _diagnosis(reply.text),
                       "prompt": prompt[-4000:], "reply": reply.text[:MAX_CODE_CHARS]}
            new_code, result = "", ""
            try:
                new_code = extract_function(reply.text, function.split(".")[-1])
                if same_code(new_code, code):
                    attempt["status"] = "unchanged"
                    result = ("your answer was identical to the original function, so the bug is still there. "
                              "You must change at least one line.")
                    new_code = ""          # no need to show the same code twice
                else:
                    (work / file).write_text(replace_function(source, function, new_code), encoding="utf-8")
                    run = run_tests(work, timeout)
                    (work / file).write_text(source, encoding="utf-8")
                    attempt.update(status="solved" if run.ok else "tests_fail", failing_after=len(run.failed),
                                   test_seconds=run.seconds)
                    result = "all tests pass." if run.ok else _result_text(run)
            except PatchError as e:
                attempt["status"], result = "bad_patch", f"the answer could not be used: {e}."
            attempts.append(attempt)
            if attempt["status"] == "solved":
                solved = True
                original = (library / file).read_text(encoding="utf-8")
                exact = (file, function) == (task["file"], task["function"]) and same_code(
                    new_code, function_source(original, function))
                break
            history.append({"code": new_code, "result": result})

    return {
        "id": task["id"], "strategy": strategy.name, "file": task["file"], "function": task["function"],
        "operator": task["operator"], "solved": solved, "exact": exact,
        "solved_at": len(attempts) if solved else None, "llm_calls": len(attempts),
        "prompt_tokens": sum(a["prompt_tokens"] for a in attempts),
        "output_tokens": sum(a["output_tokens"] for a in attempts),
        "llm_seconds": round(sum(a["llm_seconds"] for a in attempts), 2),
        "wall_seconds": round(time.time() - t_start, 2),
        "localisation_rank": rank_of(suspects, task["file"], task["function"]),
        "n_suspects": len(suspects), "initial_failing": len(first.failed),
        "attempts": attempts,
    }


def _result_text(run: TestRun) -> str:
    return "the tests still fail.\n" + run.summary(max_tests=1, max_chars=800)
