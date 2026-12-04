import pytest

from repair.report import comparison, fill_readme, mcnemar_exact, result_dirs, summarise, wilson


def test_wilson_interval():
    lo, hi = wilson(5, 10)
    assert lo == pytest.approx(0.2366, abs=1e-3) and hi == pytest.approx(0.7634, abs=1e-3)
    assert wilson(0, 0) == (0.0, 0.0)
    assert wilson(10, 10)[1] == pytest.approx(1.0)


def test_mcnemar_exact():
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(5, 5) == 1.0
    assert mcnemar_exact(6, 0) == pytest.approx(2 / 64)     # 2 * 0.5^6
    assert mcnemar_exact(0, 6) == mcnemar_exact(6, 0)


def _row(i, solved, calls=1, op="cmp", rank=1):
    return {"id": i, "solved": solved, "exact": solved, "llm_calls": calls, "prompt_tokens": 100,
            "output_tokens": 10, "wall_seconds": 5.0, "operator": op, "localisation_rank": rank,
            "n_suspects": 3}


def test_summarise_pairs_and_localisation():
    runs = {
        "single": {"a": _row("a", False), "b": _row("b", True), "c": _row("c", False, rank=2)},
        "loop": {"a": _row("a", True, 2), "b": _row("b", True), "c": _row("c", True, 4, rank=2)},
    }
    s = summarise(runs)
    assert s["n_tasks"] == 3
    assert s["strategies"]["loop"]["solved"] == 3 and s["strategies"]["single"]["solved"] == 1
    assert s["strategies"]["loop"]["calls"] == pytest.approx(7 / 3)
    pair = next(p for p in s["pairs"] if (p["a"], p["b"]) == ("loop", "single"))
    assert (pair["only_a"], pair["only_b"]) == (2, 0)
    assert s["localisation"]["top1"] == 2 and s["localisation"]["top2"] == 3


def test_first_call_noise_counts_disagreeing_first_calls():
    def row(i, first):
        r = _row(i, first)
        r["attempts"] = [{"status": "solved" if first else "tests_fail"}]
        return r

    runs = {
        "single": {"a": row("a", True), "b": row("b", False), "c": row("c", True)},
        "retry": {"a": row("a", True), "b": row("b", True), "c": row("c", True)},
        "loop": {"a": row("a", False), "b": row("b", True), "c": row("c", True)},
        "oracle": {"a": row("a", False), "b": row("b", False), "c": row("c", False)},
    }
    noise = summarise(runs)["first_call_noise"]
    assert noise["strategies"] == ["single", "retry", "loop"]       # oracle asks a different question
    assert (noise["min"], noise["max"], noise["n"]) == (1, 2, 3)


def test_result_dirs_finds_main_and_extra_models(tmp_path):
    (tmp_path / "single.jsonl").write_text("")
    (tmp_path / "llama").mkdir()
    (tmp_path / "llama" / "loop.jsonl").write_text("")
    (tmp_path / "empty").mkdir()
    assert result_dirs(tmp_path) == [tmp_path, tmp_path / "llama"]
    assert result_dirs(tmp_path / "missing") == []


def test_comparison_has_one_row_per_model():
    a = summarise({"single": {"x": _row("x", True)}})
    b = summarise({"single": {"x": _row("x", False)}, "loop": {"x": _row("x", True)}})
    table = comparison([("m1", a), ("m2", b)]).splitlines()
    assert len(table) == 4
    assert "`m1` | 1/1 (100%) | -" in table[2]
    assert "`m2` | 0/1 (0%) | 1/1 (100%)" in table[3]


def test_fill_readme_replaces_between_markers():
    text = "a\n<!-- RESULTS:START -->\nold\n<!-- RESULTS:END -->\nb"
    assert fill_readme(text, "new") == "a\n<!-- RESULTS:START -->\nnew\n<!-- RESULTS:END -->\nb"
    with pytest.raises(ValueError):
        fill_readme("no markers", "x")
