"""Searching sorted lists."""


def lower_bound(xs: list, target) -> int:
    """First index i with xs[i] >= target."""
    lo, hi = 0, len(xs)
    while lo < hi:
        mid = (lo + hi) // 2
        if xs[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    return lo


def upper_bound(xs: list, target) -> int:
    """First index i with xs[i] > target."""
    lo, hi = 0, len(xs)
    while lo < hi:
        mid = (lo + hi) // 2
        if xs[mid] <= target:
            lo = mid + 1
        else:
            hi = mid
    return lo


def binary_search(xs: list, target) -> int:
    """Index of target in xs, or -1."""
    i = lower_bound(xs, target)
    if i < len(xs) and xs[i] == target:
        return i
    return -1


def count_in_range(xs: list, lo, hi) -> int:
    """How many values v satisfy lo <= v <= hi."""
    return max(0, upper_bound(xs, hi) - lower_bound(xs, lo))


def top_k(items: list, k: int, key=None) -> list:
    if k < 0:
        raise ValueError("k must not be negative")
    return sorted(items, key=key, reverse=True)[:k]
