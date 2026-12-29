"""Replay the two independent startup checks with the shared four-terminal shunt at part limits."""
from itertools import product
import json
from math import prod

from check_charge_agreement import SIM, decide
from check_charge_front_end import STAGES, bounds

# WSK2512R1000BEA, 0.100 ohm. Bound change from the as-supplied value.
INITIAL = .001
TEMPERATURE = 35e-6*75
SOLDER = .005+.0005/.100
LOAD_LIFE = .010+.0005/.100
SHUNT_LIMIT = .030
ERROR_TRIALS = {'allocated':(.045,.003),'wider':(.050,.005)}


def examine(mark, stage, limits):
    trip = limits[('first','final')[stage]]
    analog = dict(
        live_margin_A=mark['small_half_A']-limits['live']['max_A'],
        early_ceiling_margin_A=trip['min_A']-mark['peak_A'],
        late_ceiling_excess_A=mark['peak_A']-trip['max_A'])
    analog_always = min(analog['live_margin_A'], analog['early_ceiling_margin_A'])>0
    analog_possible = mark['small_half_A']>=limits['live']['min_A'] and mark['peak_A']<=trip['max_A']
    readings = {}
    for budget,(gain,offset) in ERROR_TRIALS.items():
        readings[budget] = {}
        for sensor,fraction in [('normal',1.),('half',.5)]:
            decision = decide(mark,stage,fraction,current_gain=gain,current_offset=offset)
            readings[budget][sensor] = dict(
                permits_all_corners=analog_always and decision['always'],
                can_permit=analog_possible and decision['possible'])
    return dict(independent_analog=analog,current_and_voltage=readings)


def main():
    factors = [INITIAL,TEMPERATURE,SOLDER,LOAD_LIFE]
    extremes = [prod(1+d*x for d,x in zip(dirs,factors)) for dirs in product((-1,1),repeat=4)]
    assert 1-SHUNT_LIMIT < min(extremes) < max(extremes) < 1+SHUNT_LIMIT
    limits = {name:bounds(top,SHUNT_LIMIT) for name,top in STAGES.items()}
    result=[]
    for row in json.loads((SIM/'charge-winding-permit.json').read_text())['rows']:
        marks = [dict(peak_A=x['peak_A'],small_half_A=min(x['positive_half_A'],x['negative_half_A']),
                      peak_V=x['path_peak_V']) for x in row['commands']]
        result.append(dict(group='reference',profile=row['profile'],selector_V=row['nominal_V'],phase=row['phase_deg'],
                           line=row['line_scale'],corner=row['corner'],stages=[examine(m,i,limits) for i,m in enumerate(marks)]))
    for row in json.loads((SIM/'charge-agreement.json').read_text())['challenge']:
        result.append(dict(group='challenge',profile=row['profile'],mode=row['mode'],selector_V=row['nominal_V'],
                           phase=row['phase_deg'],stages=[examine(m,i,limits) for i,m in enumerate(row['marks'])]))
    (SIM/'startup-shunt-limits.json').write_text(json.dumps(dict(checkpoint='CB-321',hardware_verified=False,
        shunt='WSK2512R1000BEA',resistance_ohm=.100,relative_limits=[min(extremes),max(extremes)],
        shunt_error_allowance=SHUNT_LIMIT,indicated_peak_gain_and_offset_A=ERROR_TRIALS,thresholds=limits,rows=result),
        indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
