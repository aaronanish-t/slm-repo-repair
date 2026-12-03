import math

import pytest

from minilib.stats import mean, median, moving_average, percentile, stdev, variance, zscores


def test_mean():
    assert mean([1, 2, 3, 4]) == 2.5
    assert mean([5]) == 5


def test_median_odd_and_even():
    assert median([3, 1, 2]) == 2
    assert median([4, 1, 3, 2]) == 2.5
    assert median([7]) == 7


@pytest.mark.parametrize("fn", [mean, median])
def test_empty_raises(fn):
    with pytest.raises(ValueError):
        fn([])


def test_variance_and_stdev():
    data = [2, 4, 4, 4, 5, 5, 7, 9]
    assert variance(data) == pytest.approx(32 / 7)
    assert stdev(data) == pytest.approx(math.sqrt(32 / 7))
    assert variance([1, 3]) == 2


def test_variance_needs_two_values():
    with pytest.raises(ValueError):
        variance([1])


def test_percentile():
    data = [15, 20, 35, 40, 50]
    assert percentile(data, 0) == 15
    assert percentile(data, 100) == 50
    assert percentile(data, 50) == 35
    assert percentile(data, 25) == 20
    assert percentile(data, 40) == pytest.approx(29)
    assert percentile([10, 20], 30) == pytest.approx(13)


def test_percentile_rejects_bad_q():
    with pytest.raises(ValueError):
        percentile([1, 2], 101)
    with pytest.raises(ValueError):
        percentile([1, 2], -1)


def test_moving_average():
    assert moving_average([1, 2, 3, 4, 5], 2) == [1.5, 2.5, 3.5, 4.5]
    assert moving_average([1, 2, 3], 3) == [2]
    assert moving_average([1, 2, 3], 1) == [1, 2, 3]
    with pytest.raises(ValueError):
        moving_average([1, 2], 0)


def test_zscores():
    z = zscores([1, 2, 3])
    assert z == pytest.approx([-1, 0, 1])
