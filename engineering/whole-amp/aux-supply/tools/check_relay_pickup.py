"""Check bypass pickup, cold load and dissipation at several adjustable coil voltages."""
from itertools import product
import json

from check_dedicated_coil_feed import COILS_OHM, RESULT, COPPER_PER_K, LOW_V

# Allow the full 0.12 V p-p ripple magnitude on either side. The calibrated
# set point has its own 50 mV uncertainty. Retain an engineering temperature
# allowance outside the specified 0 to 50 C coefficient range.
def supply_bounds(setting):
    swing = .050 + setting * (.005 + .005 + .020) + .120
    return setting - swing, setting + swing


def assess(setting):
    low, high = supply_bounds(setting)
    cold = [r * .90 * (1 - 25 * COPPER_PER_K) for r in COILS_OHM]
    peak_current = sum(high / r for r in cold)
    # The winding temperatures here include any previous self heating.
    pickup = []
    for temp, coefficient, drop in product((25, 70, 85), (.00393, .004), (.10, .30)):
        required = 9 * (1 + coefficient * (temp - 25))
        pickup.append(dict(winding_C=temp, coefficient_per_K=coefficient,
                           driver_harness_V=drop, margin_V=low-drop-required))
    return dict(setting_V=setting, low_V=low, high_V=high, peak_A=peak_current,
                peak_W=peak_current*high, cold_bypass_coil_W=high**2/cold[0],
                hot_bypass_coil_W=high**2/(150*.9*(1+60*COPPER_PER_K)),
                minimum_pickup_margin_V=min(row['margin_V'] for row in pickup), corners=pickup)


if __name__ == '__main__':
    rows = [assess(v) for v in (12, 12.25, 12.45, 12.65)]
    chosen = next(row for row in rows if row['minimum_pickup_margin_V'] >= .4)
    result = dict(checkpoint='CB-279', model='Mean Well RS-15-12', settings=rows,
                  candidate_setting_V=chosen['setting_V'], pickup_reserve_target_V=.4,
                  available_A=1.3*.5*.8, available_W=15.6*.5*.8,
                  prior_fixed_worst_margin_V=LOW_V-.3-9*(1+.004*60),
                  rated_coil_hot_voltage_unverified=True, hardware_verified=False,
                  sources=['https://www.meanwell.com/Upload/PDF/RS-15/RS-15-SPEC.PDF',
                           'https://www.pickeringrelay.com/pdfs/67-68-high-voltage-reed-relays.pdf'])
    assert chosen['peak_A'] < result['available_A'] and chosen['peak_W'] < result['available_W']
    (RESULT.parent/'relay-pickup.json').write_text(json.dumps(result,indent=2)+'\n')
