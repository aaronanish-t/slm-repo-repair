"""Descriptive statistics on lists of numbers."""

import math


def mean(xs: list[float]) -> float:
    if not xs:
        raise ValueError("mean of empty data")
    return sum(xs) / len(xs)


def median(xs: list[float]) -> float:
    if not xs:
        raise ValueError("median of empty data")
    s = sorted(xs)
    mid = len(s) // 2
    if len(s) % 2 == 1:
        return s[mid]
    return (s[mid - 1] + s[mid]) / 2


def variance(xs: list[float]) -> float:
    """Sample variance, with n - 1 in the denominator."""
    if len(xs) < 2:
        raise ValueError("variance needs at least two values")
    m = mean(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)


def stdev(xs: list[float]) -> float:
    return math.sqrt(variance(xs))


def percentile(xs: list[float], q: float) -> float:
    """q in [0, 100], linear interpolation between the closest ranks."""
    if not xs:
        raise ValueError("percentile of empty data")
    if not 0 <= q <= 100:
        raise ValueError("q must be in [0, 100]")
    s = sorted(xs)
    pos = (len(s) - 1) * q / 100
    lo = math.floor(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def moving_average(xs: list[float], window: int) -> list[float]:
    if window < 1:
        raise ValueError("window must be at least 1")
    return [mean(xs[i:i + window]) for i in range(len(xs) - window + 1)]


def zscores(xs: list[float]) -> list[float]:
    m, sd = mean(xs), stdev(xs)
    return [(x - m) / sd for x in xs]
