import ast

import pytest

from repair.mutate import find_mutations, sample

SRC = '''LIMIT = 10


def f(xs, n):
    """Docstring with 3 numbers < 4."""
    if n <= 0 and not xs:
        return n + 1
    return xs[n // 2] * 2


class Box:
    def size(self, a):
        return a == 0 or a > 5
'''


def by_op(muts, op):
    return [m for m in muts if m.operator == op]


def test_finds_each_operator_and_skips_module_level_and_docstrings():
    muts = find_mutations(SRC, "pkg/m.py")
    assert {m.operator for m in muts} == {"cmp", "arith", "const", "bool", "not"}
    assert all(m.function in {"f", "Box.size"} for m in muts)          # LIMIT = 10 is not a site
    assert all(m.line != 5 for m in muts)                               # nor the docstring


def test_every_mutant_parses_and_changes_one_spot():
    for m in find_mutations(SRC, "pkg/m.py"):
        out = m.apply(SRC)
        ast.parse(out)
        assert out != SRC
        assert out[:m.start] == SRC[:m.start]


def test_specific_edits():
    muts = find_mutations(SRC, "pkg/m.py")
    applied = {(m.operator, m.old.strip(), m.new.strip()) for m in muts}
    assert ("cmp", "<=", "<") in applied
    assert ("cmp", "==", "!=") in applied
    assert ("arith", "+", "-") in applied
    assert ("arith", "//", "/") in applied
    assert ("bool", "and", "or") in applied
    assert ("const", "0", "1") in applied and ("const", "2", "1") in applied
    nots = by_op(muts, "not")
    assert nots and nots[0].apply(SRC).count("if n <= 0 and (xs):") == 1


def test_apply_refuses_changed_source():
    m = find_mutations(SRC, "pkg/m.py")[0]
    with pytest.raises(ValueError):
        m.apply("x" + SRC)


def test_sample_caps_per_function_and_prefers_operator_variety():
    mutants = [{"file": "a.py", "function": "f", "operator": op, "start": i, "line": i}
               for i, op in enumerate(["cmp", "cmp", "cmp", "const", "arith"])]
    mutants.append({"file": "a.py", "function": "g", "operator": "cmp", "start": 9, "line": 9})
    tasks = sample(mutants, per_function=3, seed=0)
    f_ops = [t["operator"] for t in tasks if t["function"] == "f"]
    assert len(f_ops) == 3 and set(f_ops) == {"cmp", "const", "arith"}
    assert len({t["id"] for t in tasks}) == len(tasks) == 4
