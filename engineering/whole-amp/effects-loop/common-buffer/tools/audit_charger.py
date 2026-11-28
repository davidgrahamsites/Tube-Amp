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
    print('Verified audio controls, finite reserves, corrected differential probes and raw-supply receipts.')


if __name__=='__main__':
    main()
