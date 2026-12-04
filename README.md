# Can small language models fix bugs in a repository? A test-driven repair loop, measured

[![tests](https://github.com/aaronanish-t/slm-repo-repair/actions/workflows/tests.yml/badge.svg)](https://github.com/aaronanish-t/slm-repo-repair/actions/workflows/tests.yml)

A small, fully local experiment on **repository-level bug repair with small language models**
(`qwen2.5-coder:1.5b` and `llama3.2:3b`, run on a laptop CPU through Ollama). The model gets what a developer gets:
failing tests and the code. It has to find the bug among seven modules and patch it so that the
whole test suite passes.

The question is narrow: **for a small model, how much does an iterative loop with test feedback
help compared with one attempt, and is the gain from the feedback or just from trying more
times?** To answer it, the benchmark, the localiser and the prompt are fixed, and only the
strategy changes:

| strategy | model calls | what each call sees |
|---|---|---|
| `single` | 1 | the failing tests and the top-ranked suspect function |
| `retry` | up to 4 | the same as `single`; the 2nd call on a function samples at temperature 0.7 |
| `loop` | up to 4 | the same, plus every earlier attempt on that function and the test results it produced; every call greedy |
| `loop_sampled` | up to 4 | exactly what `loop` sees, with `retry`'s temperatures (2nd call on a function sampled at 0.7) |
| `oracle` | 1 | like `single`, but on the function that really has the bug |

`retry`, `loop` and `loop_sampled` make the same calls on the same functions (two on the top
suspect, then two on the next one). `loop` and `retry` differ in two ways: `loop` sees test
feedback, and its second call on a function is greedy where `retry`'s is sampled at 0.7.
`loop_sampled` separates the two: against `retry` only the feedback differs, and against `loop`
only the sampling. `oracle` shows how much is lost to finding the wrong function.

## Results

<!-- RESULTS:START -->
Solve rate by model and strategy (details for each model below):

| model | single call, top suspect | 4 calls, no feedback, sampled retries | 4 calls, test feedback, greedy retries | 4 calls, test feedback, sampled retries | single call, true buggy function |
|---|---|---|---|---|---|
| `qwen2.5-coder:1.5b` | 21/75 (28%) | 34/75 (45%) | 31/75 (41%) | 35/75 (47%) | 25/75 (33%) |
| `llama3.2:3b` | 36/75 (48%) | 52/75 (69%) | 42/75 (56%) | 42/75 (56%) | 40/75 (53%) |

### `qwen2.5-coder:1.5b`

Model: `qwen2.5-coder:1.5b` through Ollama, greedy decoding except where noted. 75 tasks (31 functions in 7 modules). A task counts as solved only if the whole test suite passes after the patch.

| strategy | solved | 95% CI | exact restore | model calls / task | tokens / task | seconds / task |
|---|---|---|---|---|---|---|
| single call, top suspect | **21/75 (28%)** | 19-39% | 19 | 1.00 | 573 | 15 |
| 4 calls, no feedback, sampled retries | **34/75 (45%)** | 35-57% | 29 | 2.44 | 1,377 | 24 |
| 4 calls, test feedback, greedy retries | **31/75 (41%)** | 31-53% | 23 | 2.49 | 1,554 | 28 |
| 4 calls, test feedback, sampled retries | **35/75 (47%)** | 36-58% | 26 | 2.43 | 1,609 | 68 |
| single call, true buggy function | **25/75 (33%)** | 24-45% | 21 | 1.00 | 579 | 11 |

Paired comparisons on the same tasks (exact McNemar test):

| comparison | solved only by first | solved only by second | p |
|---|---|---|---|
| loop_sampled vs retry | 9 | 8 | 1 |
| loop_sampled vs loop | 11 | 7 | 0.481 |
| loop vs retry | 6 | 9 | 0.607 |
| loop vs single | 11 | 1 | 0.00635 |
| retry vs single | 14 | 1 | 0.000977 |
| oracle vs single | 5 | 1 | 0.219 |

What the model's answers did, over all model calls (`unchanged`: returned the code as it was; `bad_patch`: no usable function in the reply; `tests_fail`: a real edit that did not fix it):

| strategy | calls | solved | tests_fail | unchanged | bad_patch |
|---|---|---|---|---|---|
| single | 75 | 28% | 20% | 44% | 8% |
| retry | 183 | 19% | 21% | 49% | 11% |
| loop | 187 | 17% | 29% | 42% | 12% |
| loop_sampled | 182 | 19% | 27% | 46% | 8% |
| oracle | 75 | 33% | 21% | 36% | 9% |

Decoding noise: single, retry, loop, loop_sampled send the same first request (same prompt, greedy, same seed), yet its outcome differs between two of them on 2-5 of 75 tasks (Ollama's greedy decoding on CPU is not bit-for-bit repeatable), so a gap of a few tasks between strategies can come from decoding alone.

Localisation without a model (Ochiai, from per-test coverage): the buggy function is ranked first in 93% of tasks, in the top 2 in 97% and in the top 3 in 100%, out of 2.9 suspects on average.

Solved by bug type:

| bug type | tasks | single | retry | loop | loop_sampled | oracle |
|---|---|---|---|---|---|---|
| arith | 20 | 30% | 45% | 40% | 50% | 40% |
| bool | 5 | 80% | 80% | 100% | 80% | 80% |
| cmp | 25 | 8% | 28% | 32% | 40% | 12% |
| const | 22 | 36% | 59% | 45% | 41% | 45% |
| not | 3 | 33% | 33% | 0% | 67% | 0% |

### `llama3.2:3b`

Model: `llama3.2:3b` through Ollama, greedy decoding except where noted. 75 tasks (31 functions in 7 modules). A task counts as solved only if the whole test suite passes after the patch.

| strategy | solved | 95% CI | exact restore | model calls / task | tokens / task | seconds / task |
|---|---|---|---|---|---|---|
| single call, top suspect | **36/75 (48%)** | 37-59% | 26 | 1.00 | 595 | 30 |
| 4 calls, no feedback, sampled retries | **52/75 (69%)** | 58-79% | 37 | 1.92 | 1,109 | 45 |
| 4 calls, test feedback, greedy retries | **42/75 (56%)** | 45-67% | 30 | 2.13 | 1,493 | 63 |
| 4 calls, test feedback, sampled retries | **42/75 (56%)** | 45-67% | 31 | 2.15 | 1,482 | 112 |
| single call, true buggy function | **40/75 (53%)** | 42-64% | 28 | 1.00 | 586 | 21 |

Paired comparisons on the same tasks (exact McNemar test):

| comparison | solved only by first | solved only by second | p |
|---|---|---|---|
| loop_sampled vs retry | 2 | 12 | 0.0129 |
| loop_sampled vs loop | 4 | 4 | 1 |
| loop vs retry | 3 | 13 | 0.0213 |
| loop vs single | 6 | 0 | 0.0312 |
| retry vs single | 17 | 1 | 0.000145 |
| oracle vs single | 5 | 1 | 0.219 |

What the model's answers did, over all model calls (`unchanged`: returned the code as it was; `bad_patch`: no usable function in the reply; `tests_fail`: a real edit that did not fix it):

| strategy | calls | solved | tests_fail | unchanged | bad_patch |
|---|---|---|---|---|---|
| single | 75 | 48% | 48% | 4% | 0% |
| retry | 144 | 36% | 54% | 6% | 3% |
| loop | 160 | 26% | 66% | 7% | 1% |
| loop_sampled | 161 | 26% | 67% | 6% | 1% |
| oracle | 75 | 53% | 43% | 3% | 1% |

Decoding noise: single, retry, loop, loop_sampled send the same first request (same prompt, greedy, same seed), yet its outcome differs between two of them on 1-4 of 75 tasks (Ollama's greedy decoding on CPU is not bit-for-bit repeatable), so a gap of a few tasks between strategies can come from decoding alone.

Localisation without a model (Ochiai, from per-test coverage): the buggy function is ranked first in 93% of tasks, in the top 2 in 97% and in the top 3 in 100%, out of 2.9 suspects on average.

Solved by bug type:

| bug type | tasks | single | retry | loop | loop_sampled | oracle |
|---|---|---|---|---|---|---|
| arith | 20 | 55% | 70% | 65% | 65% | 60% |
| bool | 5 | 60% | 60% | 60% | 60% | 60% |
| cmp | 25 | 40% | 80% | 56% | 52% | 44% |
| const | 22 | 50% | 59% | 50% | 55% | 59% |
| not | 3 | 33% | 67% | 33% | 33% | 33% |
<!-- RESULTS:END -->

### What the numbers say

- **More attempts help both models.** Up to four calls with resampling raise the solve rate
  from 28% to 45% for `qwen2.5-coder:1.5b` and from 48% to 69% for `llama3.2:3b`
  (p < 0.001 for both).
- **Test feedback never beats plain resampling.** With sampling held equal (`loop_sampled` vs
  `retry`), feedback changes nothing for `qwen2.5-coder:1.5b` (35 vs 34 tasks, 9 vs 8 solved by
  only one, p = 1) and *hurts* `llama3.2:3b` (42 vs 52, 2 vs 12, p = 0.013).
- **For the 1.5B model, greedy decoding was what made the loop look worse.** Shown its own failed
  edit, the greedy `loop` submitted the *identical* edit again in 12 of 16 cases. Sampling the
  second call halves that (6 of 15), and second-call solves double (6 to 12). `retry`, which never
  sees the earlier attempt, repeats itself 1 time in 10. The overall gain from sampling inside the
  loop (35 vs 31 tasks, 11 vs 7, p = 0.48) is in the right direction but within noise.
- **For the 3B model, the feedback itself is the problem, not greedy decoding.** `loop_sampled`
  and `loop` solve the same 42 tasks (4 vs 4, p = 1), and identical repeats were already rare
  (8 of 35 greedy, 4 of 37 sampled). Its second call on the top suspect solves only 5-6 tasks with
  feedback against 11 for `retry`. These runs do not show *why*; the feedback prompt is longer and
  centred on the failed edit, and a likely reading is that llama keeps refining a wrong edit
  instead of starting fresh, but that is a hypothesis, not a measurement.
- **The two models fail in different ways.** The 1.5B coder returns the function unchanged in
  36-49% of calls, often after writing a plausible diagnosis. In the loop, right after being told
  its answer was identical to the original, it returned the same code again in 28 of 46 cases.
  The 3B model almost never does that (3-7% of calls), but 43-66% of its calls are real edits that
  still fail the tests.
- **The general 3B model beats the 1.5B code model** on the same tasks,
  significantly with every strategy except the two feedback loops: single call 48% vs 28%
  (19 tasks solved only by llama, 4 only by qwen, p = 0.003), resampling 69% vs 45% (24 vs 6,
  p = 0.001); but greedy loop 56% vs 41% (p = 0.07) and sampled loop 56% vs 47% (19 vs 12,
  p = 0.28). Feedback narrows the gap between the models because it helps neither and hurts the
  stronger one.
- **Finding the bug is not the bottleneck.** Coverage-based localisation ranks the buggy function
  first in 93% of tasks without any model call. Handing the model the true function (`oracle`)
  adds 5 points for both models (33% vs 28%, 53% vs 48%; p = 0.22 for both).
- **Off-by-one comparisons are hardest for the small coder.** `<` vs `<=` bugs are solved 8% of
  the time in one call by qwen, against 30-36% for wrong operators and constants. llama solves
  40% of them in one call and 80% with resampling.

The benchmark is small (75 tasks, greedy except the resampled calls), so the confidence intervals
are wide; the paired tests are the safer comparison. Even greedy decoding is not exactly
repeatable through Ollama: the first call is the same request in `single`, `retry`, `loop` and
`loop_sampled`, and its outcome still differs on 1-5 of the 75 tasks, so gaps of a few tasks can
be noise.

Every attempt is logged in `results/<strategy>.jsonl`: the prompt, the model's reply, the patch,
the test outcome, tokens and time. `results/mutate.log` lists every candidate bug and whether the
tests caught it.

## How it works

**1. Benchmark (`repair/mutate.py`).** `benchmark/minilib` is a small library (dates, text,
statistics, intervals, pricing, an inventory class that uses pricing, binary search) with 64
tests. Bugs are injected one at a time by mutation testing: flip a comparison (`<` to `<=`), swap
an operator (`+` to `-`), shift an integer by one, swap `and`/`or`, or drop a `not`. The edit is
made on the source text, not by re-printing the syntax tree, so the buggy file keeps its exact
formatting and the bug cannot be spotted from layout. A candidate becomes a task only if the
tests catch it, quickly and without hanging. At most 3 tasks are kept per function (different bug
types first), so no single function dominates.

**2. Running tests (`repair/testing.py`, `repair/tracer.py`).** Each task runs in a throw-away
copy of the library. A small pytest plugin records, for every test, which library functions it
called (in fixtures and in the test body) and whether it passed. Bytecode caching is off, because
a same-size edit such as `<` to `>` could otherwise load a stale `.pyc`.

**3. Localisation (`repair/localize.py`).** Spectrum-based fault localisation with the Ochiai
score: a function called by all failing tests and by few passing ones is the top suspect. This
uses no model calls, and it often points away from where the failure shows up. For example, a bug
in `is_leap_year` makes `add_days` tests fail, but `is_leap_year` still ranks first.

**4. Repair (`repair/engine.py`, `repair/patch.py`).** The prompt holds the failing tests'
short tracebacks, the source of one failing test and the suspect function. The model answers with
a one-line diagnosis (`Bug: ...`) and the corrected function. The function is parsed and swapped
into the file by its line span (methods are re-indented), and the full suite runs. An attempt is
`solved` only if every test passes. Otherwise it is `tests_fail`, `unchanged` (the model returned
the same code) or `bad_patch` (no valid definition in the reply). In `loop`, these outcomes
become the next prompt's feedback. After two failed calls on one function, `loop` and `retry`
move to the next suspect, and `loop` tells the model which function it already ruled out.

"Exact restore" counts solved tasks where the patched function is the original code again
(compared as syntax trees, ignoring formatting). Other solved patches pass every test but differ
from the original.

## Run it

Needs Python 3.11+ and [Ollama](https://ollama.com).

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
ollama pull qwen2.5-coder:1.5b

python -m repair.mutate                                 # benchmark/tasks.jsonl (already committed)
python -m repair.run --strategy single retry loop loop_sampled oracle   # results/*.jsonl, resumable
python -m repair.report                                 # tables above + results/summary.json
pytest                                                  # 99 tests; no model needed (scripted fake)

# second model: results go to their own folder and get their own tables
ollama pull llama3.2:3b
python -m repair.run --strategy single retry loop loop_sampled oracle --model llama3.2:3b --out-dir results/llama3.2-3b
```

`python -m repair.run --strategy loop --limit 5` is a quick check. `--model` takes any Ollama model.

## Layout

```
benchmark/
  minilib/            the repository to repair: 7 modules, 64 tests
  tasks.jsonl         the injected bugs (file, function, edit, failing tests)
repair/
  mutate.py           mutation operators and task generation
  testing.py          isolated test runs; tracer.py records per-test coverage
  localize.py         Ochiai fault localisation
  patch.py            extract a function from a reply, swap it into a file
  llm.py              Ollama client (standard library only)
  engine.py           strategies and the repair loop
  run.py, report.py   run the benchmark, build the tables
tests/                unit and end-to-end tests of the engine
```

## Limits

- The bugs are synthetic single-edit mutations in one small library, so this is a controlled
  benchmark of my own, not SWE-bench. Real bugs are often spread over several places and
  described in an issue rather than by tests.
- Tests define success. A patch that passes every test is counted as solved even if it differs
  from the original code. "Exact restore" is reported to show how often that happens.
- Two models and one prompt. Results for other models or prompts can differ, and the harness is
  built to compare them (`--model`).
- Times are wall-clock on a laptop CPU. For about 5 minutes of the `llama3.2:3b` loop run, other
  CPU work ran alongside it, so that row's seconds per task are slightly high. Both
  `loop_sampled` runs shared the CPU with a separate training job for their whole length, so
  their seconds per task (68 and 112) are not comparable with the other rows; solve rates and
  token counts are unaffected. One `loop_sampled` test run hit the 30 s test timeout under that
  load; the task was solved on a later attempt, so no outcome changed.
- The model's code runs locally in a temporary copy of the library, with a timeout but no other
  sandbox. That is acceptable for this library and model, but not for untrusted code in general.

## References

- R. Abreu, P. Zoeteweij, A. van Gemund, *On the Accuracy of Spectrum-based Fault Localization*,
  TAICPART 2007 (Ochiai).
- C. Le Goues et al., *GenProg: A Generic Method for Automatic Software Repair*, TSE 2012.
- C. Jimenez et al., *SWE-bench: Can Language Models Resolve Real-World GitHub Issues?*, ICLR 2024.
- C. S. Xia and L. Zhang, *Keep the Conversation Going: Fixing 162 out of 337 bugs for $0.42 each
  using ChatGPT*, 2023 (conversational repair with test feedback).

## License

[MIT](LICENSE)
