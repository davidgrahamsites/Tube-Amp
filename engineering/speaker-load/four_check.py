"""Offline checks for the four 8-ohm load. No hardware interface."""

from itertools import product
from math import isclose, sqrt

# A and B form a permanent series path. C and D add parallel branches.
# First pole adds C. Second pole connects the return to M, neither, or D.
MODES = {4: (True, "M"), 16: (False, "-"), 8: (True, "D")}
BODIES = (8.0,) * 4


def parallel(r, s):
    return r * s / (r + s)


def circuit(add_c, second, bodies=BODIES, contact=0.0):
    a, b, c, d = bodies
    left = parallel(a, c + contact) if add_c else a
    if second == "M":
        right = parallel(b, contact)
    elif second == "D":
        right = parallel(b, d + contact)
    else:
        assert second == "-"
        right = b
    current = sqrt(200 / (left + right))
    ic = current * left / (c + contact) if add_c else 0
    ir = current - current * right / b
    currents = (current * left / a, current * right / b, ic, ir if second == "D" else 0)
    watts = tuple(i*i*r for i, r in zip(currents, bodies))
    switches = (ic*ic*contact, ir*ir*contact)
    assert isclose(sum(watts) + sum(switches), 200)
    return left + right, watts, switches


def check():
    states = [circuit(*s)[0] for s in product([False, True], ["-", "M", "D"])]
    assert states == [16, 8, 12, 12, 4, 8]
    assert isclose(circuit(False, "M")[1][0], 200)
    limits = {4: 105, 8: 53.78, 16: 105}
    for target, setting in MODES.items():
        r, watts, _ = circuit(*setting)
        assert r == target
        cases = [circuit(*setting, bodies=p) for p in product((7.6, 8.4), repeat=4)]
        hot = max(max(case[1]) for case in cases)
        assert len(cases) == 16 and round(hot, 2) == limits[target]
        print(target, "ohms", [round(w) for w in watts], "W. Hottest corner", round(hot, 2))
    for loss, expected in [(0.01, 0.50), (0.05, 2.43)]:
        r, _, losses = circuit(*MODES[4], contact=loss)
        assert round(losses[1], 2) == expected
        print("Contact", loss, "ohm each. Total", round(r, 5), "ohm. Bypass W", round(losses[1], 3))
    # Screen only. No curve or mounting resistance has been established.
    total_width = 4 * 60.5 + 3 * 10
    assert (300 - total_width) / 2 == 14 and 230 - 166 == 64
    assert (150 - 2*60.5 - 10) / 2 == 9.5 and 200 - 166 == 34
    cfm = 200 * 2118.88 / (1.2 * 1005 * 15)
    assert round(cfm, 1) == 23.4
    print("Airflow, ideal CFM", round(cfm, 2), "Illustrative base limit K/W", (75-35)/200)


if __name__ == "__main__":
    check()
