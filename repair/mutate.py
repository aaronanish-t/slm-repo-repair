"""Make benchmark tasks by injecting one small bug at a time (mutation testing).

Every mutation site inside a library function becomes a candidate bug:

    cmp    flip a comparison        <  <->  <=,   >  <->  >=,   ==  <->  !=
    arith  swap an operator         +  <->  -,    *  <->  /,    //  ->  /
    const  shift an integer by one  n -> n - 1 (n -> 1 for 0)
    bool   swap a boolean operator  and <-> or
    not    drop a negation          not x -> (x)

Edits are made on the source text, not by re-printing the AST, so the buggy
file keeps its formatting and the model cannot spot the bug by its layout.
A candidate becomes a task only if the test suite catches it (at least one
test fails) without hanging: bugs the tests cannot see cannot be repaired
against those tests, and equivalent mutants are dropped the same way.

    python -m repair.mutate               # -> benchmark/tasks.jsonl
"""

from __future__ import annotations

import argparse
import ast
import json
import random
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from .paths import LIBRARY, TASKS_FILE
from .testing import run_tests, workspace

CMP = {ast.Lt: ("<", "<="), ast.LtE: ("<=", "<"), ast.Gt: (">", ">="), ast.GtE: (">=", ">"),
       ast.Eq: ("==", "!="), ast.NotEq: ("!=", "==")}
ARITH = {ast.Add: ("+", "-"), ast.Sub: ("-", "+"), ast.Mult: ("*", "/"), ast.Div: ("/", "*"),
         ast.FloorDiv: ("//", "/")}
BOOL = {ast.And: ("and", "or"), ast.Or: ("or", "and")}


@dataclass(frozen=True)
class Mutation:
    file: str            # path relative to the library root, e.g. minilib/dates.py
    function: str        # qualified name, e.g. Inventory.remove
    operator: str        # cmp, arith, const, bool, not
    start: int           # character offsets of the replaced text in the file
    end: int
    old: str
    new: str
    line: int

    def apply(self, source: str) -> str:
        if source[self.start:self.end] != self.old:
            raise ValueError(f"{self.file}: expected {self.old!r} at {self.start}, source changed")
        return source[:self.start] + self.new + source[self.end:]


def _offsets(source: str) -> list[int]:
    starts, pos = [0], 0
    for line in source.splitlines(keepends=True):
        pos += len(line)
        starts.append(pos)
    return starts


def _functions(tree: ast.Module):
    """(qualified name, node) for every function and method, outermost only."""
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node.name, node
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    yield f"{node.name}.{item.name}", item


def find_mutations(source: str, file: str) -> list[Mutation]:
    if not source.isascii():
        raise ValueError("offsets assume an ASCII source file")
    tree = ast.parse(source)
    starts = _offsets(source)

    def pos(line, col):
        return starts[line - 1] + col

    def gap(a: ast.AST, b: ast.AST):
        return pos(a.end_lineno, a.end_col_offset), pos(b.lineno, b.col_offset)

    found = []
    for qualname, fn in _functions(tree):
        body = fn.body[1:] if ast.get_docstring(fn) else fn.body   # never mutate the docstring
        for node in (n for stmt in body for n in ast.walk(stmt)):
            if isinstance(node, ast.Compare):
                operands = [node.left, *node.comparators]
                for op, a, b in zip(node.ops, operands, operands[1:]):
                    if type(op) in CMP:
                        found.append(_swap(source, file, qualname, "cmp", *gap(a, b), *CMP[type(op)], a.lineno))
            elif isinstance(node, ast.BinOp) and type(node.op) in ARITH:
                found.append(_swap(source, file, qualname, "arith", *gap(node.left, node.right),
                                   *ARITH[type(node.op)], node.lineno))
            elif isinstance(node, ast.BoolOp):
                for a, b in zip(node.values, node.values[1:]):
                    found.append(_swap(source, file, qualname, "bool", *gap(a, b), *BOOL[type(node.op)], a.lineno))
            elif isinstance(node, ast.Constant) and type(node.value) is int:
                s, e = pos(node.lineno, node.col_offset), pos(node.end_lineno, node.end_col_offset)
                new = 1 if node.value == 0 else node.value - 1
                found.append(Mutation(file, qualname, "const", s, e, source[s:e], str(new), node.lineno))
            elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
                s, e = pos(node.lineno, node.col_offset), pos(node.end_lineno, node.end_col_offset)
                inner = ast.get_source_segment(source, node.operand)
                found.append(Mutation(file, qualname, "not", s, e, source[s:e], f"({inner})", node.lineno))
    return [m for m in found if m is not None]


def _swap(source, file, qualname, operator, s, e, old_sym, new_sym, line):
    text = source[s:e]
    if old_sym not in text:
        return None
    return Mutation(file, qualname, operator, s, e, text, text.replace(old_sym, new_sym, 1), line)


def library_files(root: Path = LIBRARY) -> list[Path]:
    return sorted(p for p in (root / "minilib").glob("*.py") if p.name != "__init__.py")


def generate(root: Path = LIBRARY, timeout: float = 30.0, verbose: bool = True) -> list[dict]:
    """Run the tests against every candidate mutant and keep the ones they catch."""
    kept = []
    with workspace(root) as work:
        for path in library_files(root):
            rel = path.relative_to(root).as_posix()
            original = path.read_text(encoding="utf-8")
            for m in find_mutations(original, rel):
                (work / rel).write_text(m.apply(original), encoding="utf-8")
                run = run_tests(work, timeout=timeout)
                status = "timeout" if run.timed_out else ("killed" if run.failed else "survived")
                if verbose:
                    print(f"{status:8s} {rel}:{m.line} {m.function} {m.operator} {m.old!r} -> {m.new!r}", flush=True)
                if status == "killed" and not run.error:
                    kept.append({**asdict(m), "failing_tests": run.failed})
            (work / rel).write_text(original, encoding="utf-8")
    return kept


def sample(mutants: list[dict], per_function: int, seed: int = 0) -> list[dict]:
    """At most `per_function` tasks per function, different operators first, so no function dominates."""
    rng = random.Random(seed)
    by_fn = defaultdict(list)
    for m in mutants:
        by_fn[(m["file"], m["function"])].append(m)
    tasks = []
    for key in sorted(by_fn):
        group = by_fn[key][:]
        rng.shuffle(group)
        chosen, ops = [], set()
        for m in group:                       # one per operator first
            if m["operator"] not in ops and len(chosen) < per_function:
                chosen.append(m)
                ops.add(m["operator"])
        for m in group:                       # then fill up
            if m not in chosen and len(chosen) < per_function:
                chosen.append(m)
        tasks.extend(sorted(chosen, key=lambda m: m["start"]))
    for i, t in enumerate(tasks):
        t["id"] = f"{Path(t['file']).stem}-{t['function']}-{t['line']}-{t['operator']}-{i:03d}"
    return tasks


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--per-function", type=int, default=3)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=TASKS_FILE)
    args = ap.parse_args(argv)
    mutants = generate()
    tasks = sample(mutants, args.per_function, args.seed)
    args.out.write_text("".join(json.dumps(t) + "\n" for t in tasks), encoding="utf-8")
    print(f"{len(mutants)} mutants caught by the tests; {len(tasks)} tasks -> {args.out.name}")


if __name__ == "__main__":
    main()
