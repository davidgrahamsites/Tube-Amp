"""Allocate U6 current using two complete cycles at each calibrated return endpoint."""
from pathlib import Path
import json
import math
from hashlib import sha256

ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'evidence'
TABLE=ROOT.parent/'simulation/return-mode-current.json'
FILES=[TABLE,E/'bridge-draw.json',E/'aux-limits.json']
VOLTAGES=(14.5,15.,15.4)


def convert(table,volts,active):
    # Interpolate PVCC only. The separate analog and protection terms are planning loads.
    key='right_on_mA' if active else 'right_off_mA'
    b=table['tables']['BD']['published_by_V']
    assert b['12'][key] in (16,26) and b['18'][key] in (22,37) and 12<=volts<=18
    return .001*(b['12'][key]+(volts-12)*(b['18'][key]-b['12'][key])/6)


def check_case(z):
    assert len(z['cycles'])==2 and [q['cycle'] for q in z['cycles']]==[17,18]
    for c in z['cycles']:
        total=c['output_W']
        assert abs(total-c['common_W']-c['differential_W'])<1.e-9
        error=total-sum(c['terms_W'].values())-sum(c['stored_rate_W'].values())
        assert abs(error-c['error_W'])<1.e-12 and abs(error)<5.e-6
        assert min(c['terms_W'].values())>=0 and c['filter_peak_A']>c['filter_A']>0
        assert c['limits_V'][0]>0 and c['limits_V'][1]<15
        assert c['steps']>=z['n']-1
    a,b=z['cycles']
    return dict(name=z['test'],hz=z['hz'],resolution=z['n'],direction=z['test'].split('-')[1],
        drift_W=abs(a['output_W']-b['output_W']),demand_W=max(c['output_W'] for c in (a,b)),
        error_W=max(abs(c['error_W']) for c in (a,b)),filter_A=max(c['filter_A'] for c in (a,b)),
        bridge_peak_A=max(c['bridge_peak_A'] for c in (a,b)),leg_A=max(max(c['rms_A'][:2]) for c in (a,b)),
        final_W=b['output_W'],final_terms_W=b['terms_W'])


def evaluate(table,cases,allocation):
    cal=table['separate_analog_trial_A']+table['protection_trial_A']
    assert abs(cal-.005)<1.e-12 and table['loss_sensitivity_W']==.2
    results=[]
    for v in VOLTAGES:
        for active in (False,True):
            base=convert(table,v,active)
            for extra in (0.,.2):
                trials=[]
                for c in cases:
                    amount=base+cal+c['filter_A']+(c['demand_W']+extra)/v
                    trials.append(dict(test=c['name'],A=amount,left_W=v*(allocation-amount)))
                peak=max(trials,key=lambda x:x['A'])
                results.append(dict(rail_V=v,right_enabled=active,unmodeled_W=extra,
                   pvcc_A=base,analog_and_protection_A=cal,peak=peak,over=sum(t['left_W']<0 for t in trials)))
    return results


def run():
    table,source,aux=(json.loads(p.read_text()) for p in FILES)
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in FILES+[Path(__file__)]}
    assert source['hashes'][TABLE.name]==hashes[TABLE.name] and not source['release']
    assert hashes['bridge-draw.json'] and table['rail_V']==15
    assert VOLTAGES[0]<aux['rails']['U6']['low_V']<aux['rails']['U6']['high_V']<VOLTAGES[-1]
    allocation,={p['extra_U6_A'] for p in aux['profiles'].values()}
    assert math.isclose(allocation,.059600421156996736)
    cases=[check_case(z) for z in source['rows']]
    assert len(cases)==8 and len({(z['hz'],z['direction']) for z in cases})==6
    fine=[]
    for k in ('high','low'):
        a,b=sorted((r for r in cases if r['hz']==20000 and r['direction']==k),key=lambda r:r['resolution'])
        assert a['resolution']==1200 and b['resolution']==2400
        fine.append(abs(b['final_W']-a['final_W']))
    assert max(fine)<1.e-5
    rows=evaluate(table,cases,allocation)
    assert all((r['over']==0)==(not r['right_enabled'] and not r['unmodeled_W']) for r in rows)
    result=dict(hashes=hashes,hardware_verified=False,release=False,available_A=allocation,
      cases=cases,scenarios=rows,repeated_difference_W=fine,
      earlier_all_20kHz_A=table['all_20kHz_supply_trial_A'],
      note='Use both cycles. Take the larger draw of the two for each term. Use the 15 V waveform power unchanged for rail sensitivity. Apply the BD interpolation only to PVCC. Add the TLV9152 load, 4 mA analog and 1 mA protection once each. No carrier, magnetic, startup or thermal validation. Overspending rejects a case.')
    (E/'bridge-budget.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    for r in rows:print(r['rail_V'],r['right_enabled'],r['unmodeled_W'],r['peak'],r['over'])
    print('Drift and step change',max(c['drift_W'] for c in cases),max(fine))


if __name__=='__main__':run()
