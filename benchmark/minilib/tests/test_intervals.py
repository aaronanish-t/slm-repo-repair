import pytest

from minilib.intervals import gaps, merge, total_length


def test_merge_overlapping_and_touching():
    assert merge([(1, 3), (2, 6), (8, 10), (10, 12)]) == [(1, 6), (8, 12)]
    assert merge([(5, 7), (1, 2)]) == [(1, 2), (5, 7)]
    assert merge([(1, 10), (2, 3)]) == [(1, 10)]
    assert merge([]) == []


def test_merge_rejects_reversed_interval():
    with pytest.raises(ValueError):
        merge([(3, 1)])


def test_merge_keeps_point_intervals():
    assert merge([(4, 4)]) == [(4, 4)]


def test_total_length():
    assert total_length([(1, 3), (2, 6)]) == 5
    assert total_length([(0, 1), (5, 8)]) == 4


def test_gaps():
    assert gaps([(2, 4), (6, 8)], 0, 10) == [(0, 2), (4, 6), (8, 10)]
    assert gaps([(0, 10)], 0, 10) == []
    assert gaps([], 3, 5) == [(3, 5)]


def test_gaps_ignores_outside():
    assert gaps([(-5, 1), (9, 20)], 0, 10) == [(1, 9)]
    assert gaps([(12, 15)], 0, 10) == [(0, 10)]
