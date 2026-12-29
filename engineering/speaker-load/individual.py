"""Recalculate the manual speaker load comparison. No equipment interface."""
from math import cos, isclose, pi, radians, sqrt, tan
from decimal import Decimal

POWER = 200.0
TAPS = (4, 8, 16)


def designs(ohms):
    """Return name, parallel strings, series count and element resistance."""
    yield "single", 1, 1, ohms
    yield "pair", 2, 1, ohms * 2
    yield "four", 4, 1, ohms * 4
    yield "NSZ", {4: 8, 8: 6, 16: 4}[ohms], {4: 2, 8: 3, 16: 4}[ohms], 16


def open_result(parallel, series, r, failed):
    """Remove the failed element's path. Return None for a total open."""
    conductance = 0.0
    for branch in range(parallel):
        nodes = range(branch * series, (branch + 1) * series)
        if failed not in nodes:
            conductance += 1 / (series * r)
    return 1 / conductance if conductance else None


def check():
    count = opened = outside = 0
    direct = partial = 0
    for tap in TAPS:
        volts = sqrt(POWER * tap)
        amps = volts / tap
        assert isclose(volts * amps, POWER)
        print(f"{tap} ohms RMS {volts:.3f} V {amps:.3f} A. Peaks {volts*sqrt(2):.3f} V {amps*sqrt(2):.3f} A")
        for name, n, s, r in designs(tap):
            size = n * s
            assert isclose(open_result(n, s, r, -1), tap)
            each = (volts / s) ** 2 / r
            assert isclose(each * size, POWER)
            for i in range(size):
                after = open_result(n, s, r, i)
                count += 1
                if n == 1:
                    assert after is None
                    opened += 1
                else:
                    assert isclose(after, tap * n / (n - 1))
                    outside += after > 1.05 * tap
            # Alternative inputs give separate bounds. A tube amp is neither ideal source.
            higher_after_open = POWER / ((n - 1) * s) if n > 1 else None
            if s == 1:
                direct += size
                short_watts = None  # A zero-ohm short invalidates the fixed-voltage model.
            else:
                partial += size
                short_watts = (volts / (s - 1)) ** 2 / r
                assert isclose(short_watts, {4: 50, 8: 25, 16: 200 / 9}[tap])
                # High-corner example. Two different arrays can hide a short at 96.92%.
                high_g = (n - 1) / (s * r * 1.05) + 1 / ((s - 1) * r * 1.05)
                if tap in (8, 16):
                    assert round(100 / high_g / tap, 2) == 96.92
            print("W after open at fixed 200 W", higher_after_open, "W after short at fixed V", short_watts)
            print(name, size, 'parts', round(each, 3), 'W each. Open fault', round(after, 3) if after else 'no path')
    assert (count, opened, outside) == (71, 3, 68)
    assert (direct, partial) == (21, 50)
    print('Direct and partial short positions', direct, partial)
    print('Single opens / loss of path / high resistance', count, opened, outside)
    print('4 ohms. Remaining ohms at 5 deg', 4.2 * cos(radians(5)) - 4.04)
    print('Series L limit at 4 ohms, microhenries', 4e6 * tan(radians(5)) / (2*pi*20000))
    # Highest conductance sees the largest share of fixed total power.
    high_share = POWER * 1.01 / (1.01 + 3 * 0.99)
    assert round(high_share, 2) == 50.75
    print('Hottest cold branch at fixed 200 W and 1% tolerance', high_share)
    print('W at fixed nominal voltage and -1%', POWER / 0.99)
    print('Ideal CFM for 15 K air rise', POWER * 2118.88 / (1.2 * 1005 * 15))
    print('Two fans nominal amperes', 2 * .18)
    for fans in (1, 2):
        subtotal = sum(map(Decimal, ('19.19', '29', '2.04'))) + fans * Decimal('21.90')
        assert subtotal == Decimal('72.13' if fans == 1 else '94.03')
        probes = Decimal('25') * 3
        assert subtotal + probes == Decimal('147.13' if fans == 1 else '169.03')
        print(fans, 'fan reference CNY', subtotal, 'with three probes', subtotal+probes)


if __name__ == "__main__":
    check()
