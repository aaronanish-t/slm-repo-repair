import pytest

from minilib.search import binary_search, count_in_range, lower_bound, top_k, upper_bound

XS = [1, 3, 3, 3, 7, 9]


def test_lower_bound():
    assert lower_bound(XS, 3) == 1
    assert lower_bound(XS, 4) == 4
    assert lower_bound(XS, 0) == 0
    assert lower_bound(XS, 10) == 6
    assert lower_bound([], 1) == 0


def test_upper_bound():
    assert upper_bound(XS, 3) == 4
    assert upper_bound(XS, 9) == 6
    assert upper_bound(XS, 0) == 0


def test_binary_search():
    assert binary_search(XS, 7) == 4
    assert binary_search(XS, 1) == 0
    assert binary_search(XS, 9) == 5
    assert binary_search(XS, 5) == -1
    assert binary_search(XS, 10) == -1
    assert binary_search([], 1) == -1


def test_count_in_range():
    assert count_in_range(XS, 3, 7) == 4
    assert count_in_range(XS, 4, 6) == 0
    assert count_in_range(XS, 0, 100) == 6
    assert count_in_range(XS, 8, 2) == 0


def test_top_k():
    assert top_k([5, 1, 9, 3], 2) == [9, 5]
    assert top_k(["bb", "a", "ccc"], 1, key=len) == ["ccc"]
    assert top_k([1, 2], 0) == []
    with pytest.raises(ValueError):
        top_k([1], -1)
