"""Audit the charger receipts and regression controls without treating a failed design as a pass."""
import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1]/'results'
AUX = RESULTS.parents[2]/'aux-supply'/'results'


def read(name, folder=RESULTS):
    return json.loads((folder/(name+'.json')).read_text())['rows']


def main():
    for name, count in (('charged-bias-short',54),('vendor-bridge',132),('low-cap-charger',112),('discharge-paths',48)):
        rows=read(name)
        assert len(rows)==count
        for branch in 'AB':
            done=[r for r in rows if r.get('shorted')==branch and r['completed']]
            assert done and all(r['short_peak_A']>1 and r['pre_short_V']>1.5 for r in done), (name,branch)
        print(f'{name}: {sum(r["completed"] for r in rows)}/{count} simulations reached the end and produced measurements')
    tone=[r for r in read('vendor-bridge') if r['kind']=='tone' and r['terminal_pF']==390 and r['charger_pF']==[50,50]]
    assert len(tone)==14 and sum(r['thd_pct']>1 for r in tone)==5
    burst=read('charger-burst')
    assert len(burst)==15 and all(r['completed'] for r in burst) and max(r['event_peak_V'] for r in burst)>1.2
    dc=read('bridge-dc-load')
    assert len(dc)==72
    assert max(r['DC_A'] for r in dc if r['bias_V']==2 and r['limit_ohm']==2.2 and r['temp_C']==85)>.19
    finite=read('single-survivor')
    assert len(finite)==8 and all(r['completed'] and r['mixer_residual_V']<1 for r in finite)
    rows=read('limited-charger-load',AUX)
    assert len(rows)==576 and all(r['passed'] for r in rows)
    cold=read('nichicon-charger-load',AUX)
    assert len(cold)==768 and all(r['passed'] for r in cold if r['ESR_ohm']<.71)
    assert any(not r['passed'] for r in cold if r['ESR_ohm']==.71)
    selected=read('selected-bridge')
    assert len(selected)==129 and any(r.get('residual_V',0)>1 for r in selected)
    ready=read('charge-ready')
    assert len(ready)==93 and all(r['completed'] for r in ready)
    for r in ready:
        if r['fixture']=='audio':
            assert abs(r['gain_dB'])<=.5 and r['thd_pct']<=1
        if r['fixture'] in ('charged','burst'):
            assert r.get('quiet_peak_V',r.get('event_peak_V'))<=.7
        if r['fixture'] in ('playing','finite'):
            assert r.get('residual_V',r.get('mixer_residual_V'))<=1
    assert .999 < max(r['mixer_residual_V'] for r in ready if r['fixture']=='finite') < 1
    supply=read('charger-current-limit',AUX)
    assert len(supply)==512 and sum(r['passed'] for r in supply)==477
    margin=read('ready-margin')
    assert len(margin)==185
    assert all(r['completed'] for r in margin)
    assert max(r['thd_pct'] for r in margin if r['fixture']=='audio')<1
    assert max(abs(r['gain_dB']) for r in margin if r['fixture']=='audio')<.5
    assert max(r['mixer_residual_V'] for r in margin if r['fixture']=='finite')<.981
    assert max(r['quiet_peak_V'] for r in margin if r['fixture']=='charged')<.7
    assert max(r['residual_V'] for r in margin if r['fixture']=='playing')<1
    assert all(r['event_peak_V']<.7 for r in margin if r['fixture']=='burst' and r['completed'])
    start=read('bank-startup')
    assert len(start)==16 and all(0<r['full_mute_ready_s']<.070 for r in start)
    assert .000108 < min(r['from_lowest_falling_trip_to_1p94_s'] for r in start) < .00011
    print('Verified audio controls, finite reserves, corrected differential probes and raw-supply receipts.')


if __name__=='__main__':
    main()
