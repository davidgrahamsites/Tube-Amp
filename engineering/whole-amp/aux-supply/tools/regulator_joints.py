"""Read CB-114 power cases and screen the complete tab-to-base cooling joint."""
import json
from math import isclose

from split_regulator_sinks import JC, MODULE, evaluate


def screen():
    inputs = json.loads((MODULE / 'results/rearm-supply-load.json').read_text())
    # Complete joint changes apply only to U4 and U7. Keep other contacts at 1 K/W.
    cases = {'baseline': (2.5, 4.5, 1), 'pads_only': (2.5, 4.5, .5),
             'joint_and_sinks': (2.25, 4.15, .75), 'sinks_only': (2.25, 4.15, 1),
             'secondary_reverts': (2.25, 4.5, .75), 'primary_reverts': (2.5, 4.15, .75)}
    maxima = {name: dict.fromkeys(JC, 0) for name in cases}
    limiting = {}
    joint_limits = dict.fromkeys(JC, float('inf'))
    count = 0
    for run in inputs['rows']:
        for sample in run['rows']:
            count += 1
            watts = sample['watts']
            for device, temp in sample['junction_C'].items():
                allowed = 1 + (97 - temp) / watts[device]
                joint_limits[device] = min(joint_limits[device], allowed)
            for name, (primary, secondary, joint) in cases.items():
                temps = evaluate(watts, 70, primary, secondary, 1, .5)
                for device in ('U4', 'U7'):
                    temps[device] += (joint - 1) * watts[device]
                for device, temp in temps.items():
                    if name == 'baseline':
                        assert isclose(temp, sample['junction_C'][device], abs_tol=1e-8)
                    if name == 'joint_and_sinks' and temp > maxima[name][device]:
                        limiting[device] = dict(deck=run['deck'], curve=run['curve'],
                                                tolerance=sample['tolerance'], watts=watts)
                    maxima[name][device] = max(maxima[name][device], temp)
    films = []
    for area in (75, 100, 125):
        for thickness in (10, 25.4):
            wafer = .635e-3 / (170 * area * 1e-6)
            grease_pair = 2 * .05 * 645.16 / area * thickness / 25.4
            films.append(dict(area_mm2=area, grease_um_each=thickness, AlN_K_W=wafer,
                              grease_pair_K_W=grease_pair, slab_sum_K_W=wafer + grease_pair))
    return dict(observations=count, distinct_decks=len({r['deck'] for r in inputs['rows']}),
                ambient_C=70, transfer_K_W=.5, trial_target_C=97, design_limit_C=100,
                cases_primary_secondary_contact_K_W=cases, max_junction_C=maxima,
                limiting_joint_and_sinks=limiting, max_joint_for_97_baseline_sinks_K_W=joint_limits,
                idealized_layers_at_reference_conditions=films)


if __name__ == '__main__':
    result = screen()
    (MODULE / 'results/regulator-joints.json').write_text(json.dumps(result, indent=1) + '\n')
    for name, values in result['max_junction_C'].items():
        print(name, {k: round(t, 3) for k, t in values.items()})
