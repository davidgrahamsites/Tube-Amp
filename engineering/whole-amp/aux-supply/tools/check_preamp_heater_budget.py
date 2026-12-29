"""Check the least additional current an isolated 12.6 V heater supply could draw."""
import json
from concurrent.futures import ProcessPoolExecutor

from main_audio_load import MODULE, compare, rectifier_jobs, replay

HEATER_W = 4 * 12.6 * .15


def budget(job):
    original, feed, trial_A = job
    case, mode, profile, curve, relay_ohm, relay_v, extra, logic = original
    case = dict(case)
    if feed == 'span':
        case['negative_charger_A'] += trial_A
    result = compare(replay((case,mode,profile,curve,relay_ohm,relay_v,extra+trial_A,logic)))
    p, n = result['positive_V'], result['negative_V']
    upper_voltage = p['max'] + (n['max'] if feed == 'span' else 0)
    margins = [r['separate_U5_trial']['U4_input_min_V'] for r in result['rows']]
    return dict(feed=feed,trial_A=trial_A,raw_positive=p,raw_negative_magnitude=n,
                possible_input_W_at_most=trial_A*upper_voltage,
                U4_min_V=min(margins),winding_rms_A=result['winding_rms_A'],
                mains_V=result['mains_V'],curve=curve,deck_sha256=result['deck'],
                reservoir_uF=case['reservoir_uF'],regulation_factor=case['regulation_factor'],
                estimated_kcl_error_A=result['kcl_error_A'])


if __name__ == '__main__':
    controls = [j for j in rectifier_jobs() if j[0]['mains_V']==198 and j[3]=='cold_extra_150mV']
    assert len(controls) == 3
    # A deliberately optimistic load. At each positive-voltage peak verify
    # in the receipt that even this current cannot deliver the heater watts.
    jobs = [(j,feed,amps) for j in controls
            for feed,amps in [('control',0),('positive',.33),('span',.16)]]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(budget,jobs))
    dest = MODULE/'results/preamp-heater-budget.json'
    dest.write_text(json.dumps(dict(checkpoint='CB-236',four_warm_heaters_W=HEATER_W,
        models=['THM 15-2412WI','THM 15-4812WI'],rows=rows,hardware_verified=False),indent=1)+'\n')
