"""Preserve each 20 kHz endpoint except for the named L and C changes. Calibrate each new specimen once."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
import numpy as np
import pair_direct as direct
from pair_direct import trial,v,rm,E,read,sha
import pair_ac as ac

OUT=E/'pair-transient.json'
KEYS=('Lfilterp','Lfiltern','Cfilterp','Cfiltern')
CODE=sha(Path(__file__))
ORIGINAL=v.b.replace


def requests():
    rows=read(trial.FULL)
    assert not rows['release']and not rows['hardware_verified']and rows['generator']==v.inputs()
    # Test the limiting winding and shunt first. Include the 0.6 ohm high corner for broad positive drift.
    for multiple in (2,5,100):
        tol=np.array(ac.TIGHT)*multiple
        for side in (0,1):
            sign=side*2-1
            for label,signs in [('aligned',[sign]*4),('opposed',[sign,-sign,-sign,sign])]:
                stages=(.7,.6) if (side==1 and multiple==100 and label=='aligned') else (.7,)
                for low in stages:
                    prior,=[r for r in rows['cases'] if r['request']['hz']==20000 and r['request']['pf']==1000 and
                            r['request']['low']==low and r['request']['side']==side]
                    base=prior['request']
                    values=np.repeat(ac.NOMINAL,2)*(1+np.repeat(tol,2)*signs)
                    yield dict(base,L_uH=float(values[0]),C_nF=float(values[2]),legs=values.tolist(),
                               family=label,multiple=multiple,anchor=prior['case'],script=CODE,
                               parent=sha(trial.FULL),equations=sha(Path(ac.__file__)))


def apply(q):
    def change(d,resistance,l,c):
        assert (l,c)==(q['legs'][0],q['legs'][2])
        deck=ORIGINAL(d,resistance,l,c)
        if q['family']=='opposed':
            deck=rm.replace(deck,'Lfiltern',q['legs'][1]*1.e-6)
            deck=rm.replace(deck,'Cfiltern',q['legs'][3]*1.e-9)
        for key,value in zip(KEYS,q['legs'],strict=True):
            found,=[line for line in deck.splitlines()if line.startswith(key+' ')]
            assert abs(float(found.split()[-1])/(value*(1.e-6 if key[0]=='L'else 1.e-9))-1)<1.e-10
        return deck
    return patch.object(v.b,'replace',change)


def calculate(folder,verify,rebuild):
    meter=v.Session(folder)
    cases=[]
    for q in requests():
        with apply(q):
            record=meter.get(q,verify)
            if rebuild:assert v.build(folder,q)[-1]==record['fit']
        values=trial.check(record)
        assert record['case']==q['anchor']
        cases.append(dict(record=record,load=values))
        print('pair_test.py',len(cases),q['multiple'],q['family'],q['anchor'],
              values['voltage_Vpk'],values['margin_V'],flush=True)
    assert len(cases)==13 and CODE==sha(Path(__file__))
    assert len({x['record']['fit']['transient']for x in cases})==13
    return dict(generator=meter.inputs,source=sha(trial.FULL),hardware_verified=False,release=False,
        rows=cases,method='Use 1,000 pF across the high winding. Change only the four LC values before the low-level calibration. Use the 20 kHz high or low parts and response edge. Refit the gain once at 1 kHz. Lock it, apply the same drift and compare the 1.35 V peak audio input at 2,400 steps per cycle. No magnetic saturation, carrier or device heating feedback.')


if __name__=='__main__':
    check='--check'in sys.argv
    d=calculate(Path(sys.argv[1]),check,'--decks'in sys.argv)
    if check:assert d==read(OUT)
    else:OUT.write_text(json.dumps(d,indent=1,allow_nan=False)+'\n')
