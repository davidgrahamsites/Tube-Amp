"""Rebuild the AC sensitivity, read the two time-domain methods and check the evidence."""
from pathlib import Path
import sys
import json
from math import isclose
import network as nw
import balance
import loose

k = nw.k
ROOT = nw.ROOT
OUT = ROOT / 'evidence'
LEVEL = nw.LEVEL
TRAVEL = k.WHOLE/'revision-b/evidence/return.json'
AC = OUT/'ac.json'
SUMMARY = OUT/'summary.json'
REPO = k.WHOLE.parents[1]


def record(path, result):
    body = json.dumps(result, indent=1, allow_nan=False)+'\n'
    if sys.argv[1] == '--save':
        path.write_text(body)
    assert path.read_text() == body, path


def source_hashes(sources):
    return {str(p.relative_to(REPO)): k.sha(p) for p in sources}


def wipers(fits):
    # Preserve the cold series sum. The fixed and adjustable temperature drifts differ.
    old = k.read(TRAVEL)
    out = []
    for fixed in (5760.,6190.,6800.):
        low = 1.0025*fixed+110.6
        high = .9975*fixed+.894*5000-110.6
        targets = [r-fixed for r in fits]
        row = dict(fixed_ohm=fixed, wipers_ohm=targets, available_total_ohm=[low,high],
                   cold_fit_room_ohm=min(min(fits)-low,high-max(fits)))
        for name in ('travel','extra_5pct'):
            ends = [r['required_ohm'] for r in old[name][0]['ends']]
            assert all([r['required_ohm'] for r in x['ends']] == ends for x in old[name])
            row[name] = dict(required_ohm=ends, lower_room_ohm=ends[0]-low, upper_room_ohm=high-ends[1])
        out.append(row)
    assert all(x['cold_fit_room_ohm'] > 0 for x in out)
    assert [x['extra_5pct']['lower_room_ohm'] > 0 for x in out] == [True,True,False]
    return out


def ac_data():
    if sys.argv[1] == '--check':
        result = k.read(AC)
    else:
        rows = nw.scan()
        search = balance.solve(k.board())
        result = dict(rows=rows, bank_search=search, Cf_pF=1198., source_Vpk=.1, target_Vrms=k.TARGET,
                      frequency_count=len(k.GRID), output_Hz=k.POINTS, limits_Vpk=k.LIMITS['20000'],
                      estimate='Each prior 780 pF 5 ns cycle times the ratio of held AC gains at 20 kHz.',
                      hardware_verified=False, release=False)
        record(AC, result)
    assert len(result['rows']) == 12 and result['frequency_count']==1399
    for r in result['rows']:
        gap = abs(r['fitted']['JR1_1k_Vrms']-k.TARGET)
        if r['mode']=='unchanged':
            assert .5 < gap < .55 and r['estimated_margin_V'] < 0
        else:
            assert gap < .00001
            assert all(abs(r[s]['worst_audio_dB']) < .5 for s in ('fitted','held'))
        anchor = k.read(nw.PULSES[r['case']])
        assert all(isclose(x*r['scale'],v) for x,v in zip(anchor['fund_Vpk'],r['estimated_Vpk']))
    scan = result['bank_search']
    assert len(scan['tested'])==11 and scan['choice']['Cg_pF']==743.
    assert scan['choice']['min_margin_V'] == max(x['min_margin_V'] for x in scan['tested'])
    for case in nw.TAP:
        ref, = [r for r in result['rows'] if r['case']==case and r['mode']=='reference' and r['Cg_pF']==780]
        assert ref['held']['deck'] == scan['anchors'][case]['deck']
        # The isolated AC point and the 1,399-point sweep use different solve histories.
        assert isclose(ref['held']['JR1_20k_per_source_V'],
                       scan['anchors'][case]['held_20k_per_source_V'], rel_tol=1e-9)
    return result


def validate_choice(search):
    if sys.argv[1]=='--check':
        return
    for i, case in enumerate(nw.TAP):
        point = search['estimates'][i]
        cold = nw.net(k.board(), case, 743., nw.TRIAL, point['trim_ohm'], 'fit')
        wave, _ = k.sweep(cold,True)
        assert abs(abs(wave['fx_return'][0])*.1/(2**.5)-k.TARGET)<.00001
        held = nw.net(k.board(),case,743.,nw.TRIAL,point['trim_ohm'],'held')
        assert k.fingerprint(held) == point['deck']
        tone = 'Bpedal pedal 0 V=1.35*min(time*20000/2,1)*sin(2*pi*20000*time)'
        assert k.fingerprint(held.replace(k.AC,tone)) == k.read(OUT/f'{case}-average.json')['result']['deck']


def compare(case, solution):
    def read(kind):
        doc = k.read(OUT/f'{case}-{kind}.json')
        assert (doc['bank_totals_pF'],doc['n'],doc['fixed_ohm']) == ([1198.,743.],nw.TRIAL,5760.)
        assert not doc['hardware_verified'] and not doc['release']
        item = doc['result']
        assert item['case']==case and item['trim_ohm']==solution['trim_ohm']
        return item
    average, pulse = read('average'), read('switched')
    assert average['Hz']==20000 and average['steps']==1200 and average['source_Vpk']==1.35
    assert pulse['average_deck']==average['deck']
    assert pulse['cycles']==[14,15,16,17,18] and len(pulse['fund_Vpk'])==5
    assert pulse['step_ns']==10 and abs(pulse['stop_s']-.0009)<1e-12
    assert max(pulse['winding_error_V']) < 1e-7 and max(x[1] for x in pulse['gates_V'].values()) < -10.
    low, high = k.LIMITS['20000']
    vals = pulse['fund_Vpk']
    margins = [min(v-low,high-v) for v in vals]
    assert margins == pulse['margin_V'] and pulse['passed']==(min(margins)>=0)
    a = average['values']['fx_return']['fund']
    assert isclose(min(a-low,high-a),average['margin_V'], abs_tol=1e-10)
    return dict(case=case,trim_ohm=solution['trim_ohm'],average_Vpk=a,average_margin_V=average['margin_V'],
                estimate_Vpk=solution['estimated_Vpk'][-1],switched_Vpk=vals[-1],
                switched_margin_V=min(margins),switched_pass=bool(min(margins)>=0),
                worst_cycle=pulse['cycles'][margins.index(min(margins))],accepted_points=pulse['points'],
                max_estimate_error_V=max(abs(a-b) for a,b in zip(vals,solution['estimated_Vpk'])))


def main():
    ac = ac_data()
    selected = ac['bank_search']['choice']
    validate_choice(selected)
    records = [compare(q,s) for q,s in zip(nw.TAP,selected['estimates'])]
    fixed = wipers([5760.+r['trim_ohm'] for r in records])
    sources = [TRAVEL, AC, nw.AUDIO, *nw.PULSES.values(), k.MAIN,k.REVERB,k.F,k.bind.OUT,
        Path(k.sp.__file__), k.SIM/'mable-filter-trial.json', k.SIM/'return-filter-parts.json',
        loose.LEVELS, loose.SWEEP, loose.OBSERVATIONS, loose.REFERENCE,
        *[LEVEL/name for name in ('bench.py','loaded.py','strong.py','switching.py','recovery/solve_k.py',
            'recovery/fixture_k.py','recovery/transformer.py','reserve/basis.py','reserve/fit.py')],
        *[ROOT/name for name in ('study.py','network.py','balance.py','loose.py','transient.py')],
        *[OUT/f'{case}-{kind}.json' for case in nw.TAP for kind in ('average','switched')]]
    result = dict(inputs=source_hashes(sources), bench=loose.calculate(nw.BASE,nw.TRIAL), cases=records,
        adjustment=fixed, ratios=[nw.BASE,nw.TRIAL], limits_Vpk=k.LIMITS['20000'],
        hardware_verified=False, release=False, choice_conditional_only=True)
    record(SUMMARY, result)
    print('12 AC comparisons, 22 balance calculations and 4 transient records checked.')
    for row in records: print(row)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--save'],['--check'],['--replay'])
    main()
