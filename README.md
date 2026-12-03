# Can a 1.5B code model fix bugs in a repository? A test-driven repair loop, measured

[![tests](https://github.com/aaronanish-t/slm-repo-repair/actions/workflows/tests.yml/badge.svg)](https://github.com/aaronanish-t/slm-repo-repair/actions/workflows/tests.yml)

A small, fully local experiment on **repository-level bug repair with a small language model**
(`qwen2.5-coder:1.5b`, run on a laptop CPU through Ollama). The model gets what a developer gets:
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
| `loop` | up to 4 | the same, plus every earlier attempt on that function and the test results it produced |
| `oracle` | 1 | like `single`, but on the function that really has the bug |

`retry` and `loop` make the same calls on the same functions (two on the top suspect, then two on
the next one), so **the difference between them is the effect of test feedback alone**. `oracle`
shows how much is lost to finding the wrong function.

## Results

<!-- RESULTS:START -->
_Run the commands below to fill this in._
<!-- RESULTS:END -->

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
python -m repair.run --strategy single retry loop oracle   # results/*.jsonl, resumable
python -m repair.report                                 # tables above + results/summary.json
pytest                                                  # 94 tests; no model needed (scripted fake)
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
- One model and one prompt. Results for other models or prompts can differ, and the harness is
  built to compare them (`--model`).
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
