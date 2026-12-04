"""Summarise results/*.jsonl into tables and write them into the README.

    python -m repair.report

Solve rates come with Wilson 95% intervals. Strategies are compared on the
same tasks with an exact McNemar test (a sign test on the tasks where exactly
one of the two strategies succeeded), which is the right test for paired
success/failure outcomes.
"""

from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from pathlib import Path

from .paths import RESULTS_DIR, ROOT, TASKS_FILE

ORDER = ["single", "retry", "loop", "oracle"]
LABELS = {
    "single": "single call, top suspect",
    "retry": "4 calls, no feedback (resampling)",
    "loop": "4 calls, test feedback (repair loop)",
    "oracle": "single call, true buggy function",
}
PAIRS = [("loop", "retry"), ("loop", "single"), ("retry", "single"), ("oracle", "single")]
README = ROOT / "README.md"
START, END = "<!-- RESULTS:START -->", "<!-- RESULTS:END -->"


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact p-value; b and c are the two kinds of discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def load(results_dir: Path = RESULTS_DIR) -> dict[str, dict[str, dict]]:
    runs = {}
    for name in ORDER:
        path = results_dir / f"{name}.jsonl"
        if path.exists():
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
            runs[name] = {r["id"]: r for r in rows}
    return runs


def summarise(runs: dict[str, dict[str, dict]]) -> dict:
    common = set.intersection(*(set(r) for r in runs.values())) if runs else set()
    out = {"n_tasks": len(common), "strategies": {}, "pairs": [], "by_operator": defaultdict(dict)}
    for name, rows in runs.items():
        rs = [rows[i] for i in sorted(common)]
        k, n = sum(r["solved"] for r in rs), len(rs)
        lo, hi = wilson(k, n)
        out["strategies"][name] = {
            "solved": k, "n": n, "rate": k / n if n else 0.0, "ci95": [lo, hi],
            "exact": sum(r["exact"] for r in rs),
            "calls": sum(r["llm_calls"] for r in rs) / max(n, 1),
            "tokens": sum(r["prompt_tokens"] + r["output_tokens"] for r in rs) / max(n, 1),
            "output_tokens": sum(r["output_tokens"] for r in rs) / max(n, 1),
            "seconds": sum(r["wall_seconds"] for r in rs) / max(n, 1),
        }
        statuses = [a["status"] for r in rs for a in r.get("attempts", [])]
        out["strategies"][name]["attempt_status"] = {s: statuses.count(s) for s in sorted(set(statuses))}
        for op in sorted({r["operator"] for r in rs}):
            sub = [r for r in rs if r["operator"] == op]
            out["by_operator"][op][name] = (sum(r["solved"] for r in sub), len(sub))
    for a, b in PAIRS:
        if a in runs and b in runs:
            only_a = sum(runs[a][i]["solved"] and not runs[b][i]["solved"] for i in common)
            only_b = sum(runs[b][i]["solved"] and not runs[a][i]["solved"] for i in common)
            out["pairs"].append({"a": a, "b": b, "only_a": only_a, "only_b": only_b,
                                 "p": mcnemar_exact(only_a, only_b)})
    any_run = next(iter(runs.values()), {})
    ranks = [any_run[i]["localisation_rank"] for i in common]
    out["localisation"] = {
        "top1": sum(r == 1 for r in ranks), "top2": sum(r is not None and r <= 2 for r in ranks),
        "top3": sum(r is not None and r <= 3 for r in ranks), "n": len(ranks),
        "mean_suspects": sum(any_run[i]["n_suspects"] for i in common) / max(len(common), 1),
    }
    out["by_operator"] = dict(out["by_operator"])
    return out


def _pct(k, n):
    return f"{100 * k / n:.0f}%" if n else "-"


def tables(s: dict, tasks: list[dict], model: str) -> str:
    n = s["n_tasks"]
    lines = [f"Model: `{model}` through Ollama, greedy decoding except where noted. "
             f"{n} tasks ({len({(t['file'], t['function']) for t in tasks})} functions in 7 modules). "
             "A task counts as solved only if the whole test suite passes after the patch.", "",
             "| strategy | solved | 95% CI | exact restore | model calls / task | tokens / task | seconds / task |",
             "|---|---|---|---|---|---|---|"]
    for name in ORDER:
        if name not in s["strategies"]:
            continue
        r = s["strategies"][name]
        lo, hi = r["ci95"]
        lines.append(f"| {LABELS[name]} | **{r['solved']}/{r['n']} ({100 * r['rate']:.0f}%)** | "
                     f"{100 * lo:.0f}-{100 * hi:.0f}% | {r['exact']} | {r['calls']:.2f} | {r['tokens']:,.0f} | "
                     f"{r['seconds']:.0f} |")
    lines += ["", "Paired comparisons on the same tasks (exact McNemar test):", "",
              "| comparison | solved only by first | solved only by second | p |", "|---|---|---|---|"]
    for p in s["pairs"]:
        lines.append(f"| {p['a']} vs {p['b']} | {p['only_a']} | {p['only_b']} | {p['p']:.3g} |")
    lines += ["", "What the model's answers did, over all model calls (`unchanged`: returned the code as it was; "
              "`bad_patch`: no usable function in the reply; `tests_fail`: a real edit that did not fix it):", "",
              "| strategy | calls | solved | tests_fail | unchanged | bad_patch |", "|---|---|---|---|---|---|"]
    for name in ORDER:
        if name in s["strategies"]:
            st = s["strategies"][name].get("attempt_status", {})
            total = sum(st.values())
            lines.append(f"| {name} | {total} | " + " | ".join(
                _pct(st.get(k, 0), total) for k in ("solved", "tests_fail", "unchanged", "bad_patch")) + " |")
    loc = s["localisation"]
    lines += ["", f"Localisation without a model (Ochiai, from per-test coverage): the buggy function is ranked "
              f"first in {_pct(loc['top1'], loc['n'])} of tasks, in the top 2 in {_pct(loc['top2'], loc['n'])} "
              f"and in the top 3 in {_pct(loc['top3'], loc['n'])}, out of {loc['mean_suspects']:.1f} suspects "
              "on average.", "", "Solved by bug type:", ""]
    names = [x for x in ORDER if x in s["strategies"]]
    lines += ["| bug type | tasks | " + " | ".join(names) + " |", "|---|---|" + "---|" * len(names)]
    for op, per in sorted(s["by_operator"].items()):
        total = next(iter(per.values()))[1]
        lines.append(f"| {op} | {total} | " + " | ".join(_pct(*per[x]) for x in names) + " |")
    return "\n".join(lines)


def fill_readme(text: str, block: str) -> str:
    pattern = re.compile(re.escape(START) + ".*?" + re.escape(END), re.DOTALL)
    if not pattern.search(text):
        raise ValueError("README has no results markers")
    return pattern.sub(lambda _: f"{START}\n{block}\n{END}", text)


def result_dirs(results_dir: Path = RESULTS_DIR) -> list[Path]:
    """results/ holds the main model; each subfolder with result files holds another model."""
    dirs = [results_dir] + sorted(p for p in results_dir.iterdir() if p.is_dir()) if results_dir.exists() else []
    return [d for d in dirs if any((d / f"{name}.jsonl").exists() for name in ORDER)]


def model_name(runs: dict[str, dict[str, dict]]) -> str:
    return next(iter(next(iter(runs.values())).values())).get("model", "?")


def comparison(models: list[tuple[str, dict]]) -> str:
    """One row per model: solve rate of each strategy."""
    names = [x for x in ORDER if any(x in s["strategies"] for _, s in models)]
    lines = ["| model | " + " | ".join(LABELS[x] for x in names) + " |", "|---|" + "---|" * len(names)]
    for model, s in models:
        cells = []
        for x in names:
            r = s["strategies"].get(x)
            cells.append(f"{r['solved']}/{r['n']} ({100 * r['rate']:.0f}%)" if r else "-")
        lines.append(f"| `{model}` | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main():
    dirs = result_dirs()
    if not dirs:
        raise SystemExit("no results yet: run python -m repair.run first")
    tasks = [json.loads(line) for line in TASKS_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    models = []
    for d in dirs:
        runs = load(d)
        s = summarise(runs)
        (d / "summary.json").write_text(json.dumps(s, indent=2), encoding="utf-8")
        models.append((model_name(runs), s))
    if len(models) == 1:
        block = tables(models[0][1], tasks, models[0][0])
    else:
        block = "\n\n".join(["Solve rate by model and strategy (details for each model below):", comparison(models)]
                            + [f"### `{m}`\n\n" + tables(s, tasks, m) for m, s in models])
    README.write_text(fill_readme(README.read_text(encoding="utf-8"), block), encoding="utf-8")
    print(block)


if __name__ == "__main__":
    main()
