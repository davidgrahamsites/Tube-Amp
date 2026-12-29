"""Compare the two video circuits at fixed total power. No device I/O."""

from itertools import product
from math import isclose

WATTS = 200.0
PART = 8.0
# Each tuple is a parallel group. The groups are in series.
SINGLE = ((0,),)
PAIR = ((0, 1),)
FOUR = ((0, 1), (2, 3))
SERIES = ((0,), (2,))
MIXED = ((0, 1), (2,))


def evaluate(groups, parts, opened=None):
    """Return input ohms and individual watts. An open circuit has no result."""
    active = [tuple(i for i in group if i != opened) for group in groups]
    if not all(active):
        return None
    resistance = [1 / sum(1 / parts[i] for i in group) for group in active]
    total = sum(resistance)
    current_sq = WATTS / total
    watts = [0.0] * len(parts)
    for group, ohms in zip(active, resistance):
        for i in group:
            watts[i] = current_sq * ohms**2 / parts[i]
    assert isclose(sum(watts), WATTS)
    return total, watts


def check():
    nominal = (PART,) * 4
    corners = list(product((PART * 0.95, PART * 1.05), repeat=4))
    assert len(corners) == 16
    cases = (
        (SINGLE, 8, 200, 200, None),
        (PAIR, 4, 100, 105, 8),
        (FOUR, 8, 50, 53.78, 12),
        (SERIES, 16, 100, 105, None),
    )
    for groups, target, typical, peak, fault in cases:
        total, watts = evaluate(groups, nominal)
        assert total == target and max(watts) == typical
        hottest = max(max(evaluate(groups, p)[1]) for p in corners)
        assert round(hottest, 2) == peak
        for group in groups:
            for i in group:
                result = evaluate(groups, nominal, opened=i)
                assert (None if result is None else result[0]) == fault
        print(groups, total, "ohms. Max nominal / corner W", typical, round(hottest, 2),
              "Single open ohms", fault)
    total, watts = evaluate(MIXED, nominal)
    assert total == 12 and isclose(max(watts), 400 / 3)
    print("Mixed selection", total, "ohms. Max W", round(max(watts), 2))


if __name__ == "__main__":
    check()
