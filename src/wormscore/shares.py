"""A share of animals as text: its percentage and its 95% interval, worked out from the counts.

Kept apart from stats.py, which loads SciPy, so the home screen can use it without waiting for that.
"""
import math


def wilson_bounds(k, n, z=1.959964):
    """95% Wilson score interval for k of n, in percent, not rounded. None when n is 0."""
    if not n:
        return None
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return 100 * max(0.0, c - h), 100 * min(1.0, c + h)


def percent(v):
    """A percentage as published tables give it (Cole 2015, Table 1): whole numbers, with one decimal
    under 10% and over 90%, where it still says something. 0 and 100 stay whole. v is the unrounded
    value, so nothing is rounded twice."""
    if v <= 1e-9 or v >= 100 - 1e-9:
        return "0" if v < 50 else "100"
    return f"{v:.0f}" if 9.95 <= v <= 90 else f"{v:.1f}"


def share(k, n):
    """'75%, 95% CI 30 to 95' for 3 of 4; '' for a group with no animals."""
    if not n:
        return ""
    low, high = wilson_bounds(k, n)
    return f"{percent(100 * k / n)}%, 95% CI {percent(low)} to {percent(high)}"
