"""Run repair strategies over the benchmark. Resumable: finished tasks are skipped.

    python -m repair.run --strategy single loop retry oracle
    python -m repair.run --strategy loop --limit 5          # quick check

Each strategy writes one JSON line per task to results/<strategy>.jsonl,
with the full trace (prompts, replies, test results, tokens, time).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .engine import STRATEGIES, solve
from .llm import DEFAULT_MODEL, Ollama
from .paths import RESULTS_DIR, TASKS_FILE


def load_tasks(path: Path = TASKS_FILE) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def done_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {json.loads(line)["id"] for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--strategy", nargs="+", choices=sorted(STRATEGIES), default=["single", "retry", "loop", "oracle"])
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--limit", type=int, default=0, help="only the first N tasks")
    ap.add_argument("--out-dir", type=Path, default=RESULTS_DIR)
    args = ap.parse_args(argv)

    tasks = load_tasks()
    if args.limit:
        tasks = tasks[:args.limit]
    llm = Ollama(args.model)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name in args.strategy:
        out = args.out_dir / f"{name}.jsonl"
        skip = done_ids(out)
        solved = total = 0
        for task in tasks:
            if task["id"] in skip:
                continue
            result = solve(task, STRATEGIES[name], llm)
            result["model"] = args.model
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(result) + "\n")
            solved += result["solved"]
            total += 1
            print(f"[{name}] {task['id']}: {'SOLVED' if result['solved'] else 'failed'} "
                  f"in {result['llm_calls']} calls, {result['wall_seconds']:.0f}s "
                  f"(running {solved}/{total})", flush=True)


if __name__ == "__main__":
    main()
