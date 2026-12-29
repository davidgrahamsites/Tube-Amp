"""Bound retained preamp charge before the independent monitor can permit a restart."""
from hashlib import sha256
from itertools import product
import json
from math import exp, log, sqrt
from pathlib import Path


AMP = Path(__file__).resolve().parents[1]
SIM = AMP / 'simulation'
HD = AMP.parent / 'component-selection/heater-divider-rating'


def discharge(pre, early, c_pre, c_early, link, bleed, leakage):
    """Solve the two reservoir node equations with a constant inward leakage."""
    steady = leakage * bleed
    a = (1 / link + 1 / bleed) / c_pre
    b = 1 / (link * c_early)
    determinant = b / (bleed * c_pre)
    fast = (a + b + sqrt((a + b)**2 - 4 * determinant)) / 2
    slow = determinant / fast
    rate = ((early - pre) / link - pre / bleed + leakage) / c_pre
    fast_amp = (-rate - slow * (pre - steady)) / (fast - slow)
    slow_amp = pre - steady - fast_amp

    def voltage(t):
        return steady + slow_amp * exp(-slow * t) + fast_amp * exp(-fast * t)

    peak_time = 0.
    if rate > 0 and slow_amp > 0:
        peak_time = log(-fast * fast_amp / (slow * slow_amp)) / (fast - slow)
    peak = voltage(peak_time)
    below = peak_time
    if peak > 20:
        high = 1.
        while voltage(peak_time + high) > 20:
            high *= 2
        lo, hi = peak_time, peak_time + high
        for _ in range(55):
            mid = (lo + hi) / 2
            if voltage(mid) > 20:
                lo = mid
            else:
                hi = mid
        below = hi
    return dict(peak_time_s=peak_time, peak_pre_V=peak,
                final_downcross_20V_s=below, equilibrium_V=steady)


def integrate_peak(pre, early, c_pre, c_early, link, bleed, leakage):
    """Independent trapezoidal nodal solve over the first five seconds."""
    dt = .0005
    g, h, p, e = 1 / link, 1 / bleed, 2 * c_pre / dt, 2 * c_early / dt
    det = (p + g + h) * (e + g) - g**2
    peak = pre
    for _ in range(round(5 / dt)):
        rhs_p = (p - g - h) * pre + g * early + 2 * leakage
        rhs_e = g * pre + (e - g) * early
        pre, early = ((e + g) * rhs_p + g * rhs_e) / det, (g * rhs_p + (p + g + h) * rhs_e) / det
        peak = max(peak, pre)
    return peak


def main():
    paths = (SIM / 'preamp-local-cut.json', SIM / 'preamp-cut-driver.json',
             HD / 'results/reset-bounds.json', HD / 'series-contract.json',
             AMP / 'tools/check_main_winding_supply.py', AMP / 'tools/check_early_rail_start.py')
    cut, driver, reset, series = [json.loads(p.read_text()) for p in paths[:4]]
    native_supply, modification = [p.read_text() for p in paths[4:]]
    for source in ('C25 pre 0 50u', 'C13 pre 0 50u', 'C12 early 0 50u', 'R17 pre early 10k', 'R507 href 0 39k'):
        assert source in native_supply
    for source in ('R506 pre href 39k', 'Cupref pre href 100n', 'C505 href 0 100n'):
        assert source in modification
    raw = cut['fixed_diagnostic_input_V']
    leakage = cut['leakage_trial_A']
    reset_floor = reset['candidate']['minimum_V']
    preload = series['topology']['preload_ohm']
    # Allow five percent on either remaining bleeder and one open branch.
    r_preload, r_heater = preload * 1.05, 2 * 39000 * 1.05
    bleeds = {'both': 1 / (1/r_preload + 1/r_heater),
              'heater_reference_open': r_preload, 'preload_open': r_heater}
    caps = (45e-6, 55e-6, 90e-6, 110e-6)
    rows = []
    for c_pre, c_early, link, (name, bleed), start in product(
            caps, (45e-6, 55e-6), (9900., 10100.), bleeds.items(), ((300., 300.), (0., raw))):
        row = discharge(*start, c_pre, c_early, link, bleed, leakage)
        rows.append(dict(pre_cap_F=c_pre, early_cap_F=c_early, R17_ohm=link, bleed=name,
                         effective_bleed_ohm=bleed, initial_V=start, **row))
    rebound = max((r for r in rows if r['initial_V'][0] == 0), key=lambda r: r['peak_pre_V'])
    numerical = integrate_peak(*rebound['initial_V'], rebound['pre_cap_F'], rebound['early_cap_F'],
                               rebound['R17_ohm'], rebound['effective_bleed_ohm'], leakage)
    assert abs(numerical - rebound['peak_pre_V']) < .001
    assert rebound['peak_pre_V'] > reset_floor

    # With B_PRE continuously at or below 20 V, B_EARLY discharges through
    # R17 at least this fast. Ignore other early-rail discharge paths.
    low = 20.
    tau = max(r['R17_ohm'] * r['early_cap_F'] for r in rows)
    # Assign all charge of both small heater bypasses, plus CB-338's local
    # store and one 550 V step through 1 nF, to the smallest surviving bank.
    charges = dict(heater_bypasses_C=2*110e-9*raw, local_C=driver['local_charge_trial_C'],
                   switch_feedthrough_C=1e-9*raw)
    injected = sum(charges.values()) / min(caps)
    assert leakage * max(bleeds.values()) < low
    dwell = []
    for seconds in (0., 1., 2., 3., 4.):
        early = low + (raw-low) * exp(-seconds / tau)
        ceiling = max(early, low, leakage * max(bleeds.values())) + injected
        dwell.append(dict(time_s=seconds, early_bound_V=early, pre_rebound_bound_V=ceiling,
                          reset_margin_V=reset_floor-ceiling))
    assert dwell[-1]['reset_margin_V'] > 2 and dwell[2]['reset_margin_V'] < 0
    report = dict(checkpoint='CB-348', hardware_verified=False, sources_sha256={
        str(p.relative_to(AMP.parent)): sha256(p.read_bytes()).hexdigest() for p in paths},
        initial_early_ceiling_V=raw, low_qualification_V=low, leakage_A=leakage,
        minimum_reset_V=reset_floor, slowest_link_s=tau, charge_allowances=charges,
        injected_step_V=injected, highest_leakage_equilibrium_V=leakage*max(bleeds.values()),
        diagnostic_rebound=rebound, independent_trapezoidal_peak_V=numerical,
        dwell_trials=dwell, rows=rows,
        scope='Two passive reservoir nodes while the independent series disconnect is off. '
              'Bounded by one surviving preamp capacitor and one surviving discharge path. '
              'The timing condition is continuous actual rail voltage at or below 20 V, followed '
              'by valid monitor and reference and a fresh request. Charged heater bypasses and '
              'allocated local charges have a separate allowance. Other externally driven return paths, '
              'sensing error, monitor startup, low-state qualification and hardware timing remain to verify.')
    (SIM / 'preamp-restart.json').write_text(json.dumps(report, indent=1, allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
