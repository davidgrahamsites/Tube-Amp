"""Find filter trials for a measured winding. Never compensate a meter with the board filter."""
import json
from pathlib import Path
from hashlib import sha256
import sys

import numpy as np
import return_model as rm
import overload as ol

FREQ=np.arange(100,20001,100)
TARGET=sum(rm.LIMITS['20000'])/2
BASE=rm.VALUES
CAPS=(330,360,390,430,470,510,560,620,680,750,820,910,1000,1100,1200,1300,1500,1600,1800,2000,2200,2400,2700)
ADDS=(0,10,15,22,33,47,68,82,100,150,220)
def caps(low,high):
    return {a+b:(a,b) for a in CAPS for b in reversed(ADDS) if low<=a+b<=high}


def transfer(d):
    sp=rm.m.sp
    sp.load(d)
    try:
        sp.cmd('op')
        sp.cmd('ac lin 200 100 20000')
        r=np.array(sp.vector('v(fx_return)'))
        assert np.isfinite(r).all() and len(r)==200
        return abs(r)/abs(r[9])
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def normalize(v):
    return rm.proxy(FREQ,v)/rm.proxy(1000,v)


def select(old,base_response,untuned):
    ratio=untuned/base_response
    fb=caps(850,2300)
    g=caps(550,1200)
    after=[]
    ref=normalize(BASE)
    for cf in fb:
        for cg in g:
            v=(*BASE[:5],cf*1e-12,cg*1e-12,*BASE[7:])
            d=normalize(v)/ref
            band=20*np.log10(ratio*d)
            err=abs(TARGET-old*d[-1])
            if err<=1.25:
                score=err+.80*max(abs(band))+.04*((fb[cf][1]>0)+(g[cg][1]>0))
                after.append((float(score),cf,cg,float(old*d[-1]),v))
    score,cf,cg,guess,v=min(after)
    return dict(score=score,parts=v,pF=[fb[cf],g[cg]],options=len(fb)*len(g),within_nominal_target=len(after),estimated_V=guess)


def test(folder):
    result=rm.m.OUT/'return.json'
    old=json.loads(result.read_text())['rows']
    ref=rm.original(folder)
    control=transfer(rm.make(ref)[0])
    rows=[]
    for i in (30,31,32,33):
        scenario=old[i]['key']['scenario']
        base=ref
        if 'high_pF' in scenario:
            base=rm.trial.change(base,'.end',"Cport port 0 %sp\n.end"%scenario['high_pF'])
        adjust=scenario.get('adjust',{})
        d,_,_=rm.make(base,variant=adjust)
        assert rm.fixture_hash(d)==old[i]['key']['deck_sha256']
        amp=old[i]['result']['JR1']['fundamental_Vpk']
        untuned=transfer(d)
        chosen=select(amp,control,untuned)
        print('case',i,amp,chosen['pF'],chosen['estimated_V'],flush=True)
        band=rm.extremes(nominal=chosen['parts'])
        trials=[]
        for name,values,gain in [('nominal',chosen['parts'],20),
                                 ('low',band['bounds'][20000][0]['parts'],19),
                                 ('high',band['bounds'][20000][1]['parts'],21)]:
            d,leg,y=rm.make(base,values,gain,adjust)
            delta=20*np.log10(transfer(d)/control)
            key=sha256((rm.fixture_hash(d)+str(scenario)+sha256(Path(ol.__file__).read_bytes()).hexdigest()).encode()).hexdigest()
            tmp=folder/f'tuning-{i}-{name}.json'
            if tmp.exists() and json.loads(tmp.read_text())['key']==key:
                outcome=json.loads(tmp.read_text())['outcome']
            else:
                outcome=ol.process(d,scenario)
                tmp.write_text(json.dumps(dict(key=key,outcome=outcome),allow_nan=False))
            print(name,outcome['JR1']['fundamental_Vpk'],outcome['signed_margin_V'],max(abs(delta)),flush=True)
            trials.append(dict(condition=name,leg_ohm=leg,bridge_dB=gain,fitted_Vrms=y,parts=values,
                       max_change_dB=float(max(abs(delta))),worst_Hz=int(FREQ[np.argmax(abs(delta))]),
                       relative_dB=[float(delta[k]) for k in (0,9,49,99,149,199)],result=outcome))
        rows.append(dict(source_index=i,scenario=scenario,prior_peak_V=amp,prior_max_change_dB=float(max(abs(20*np.log10(untuned/control)))),
                         selection=chosen,ideal_corners=band['count'],trials=trials))
    record=dict(objective_Vpk=TARGET,control_sha256=sha256(result.read_bytes()).hexdigest(),measured=False,
          reference='20 dB, one filter, no probe. Adjust gain at 1 kHz. Compare 200 AC magnitudes from 100 Hz to 20 kHz relative to the original nominal winding. Check 20 kHz at strong input with the two selected component corners. Check physical part availability after winding measurements.',
          relative_Hz=[100,1000,5000,10000,15000,20000],pF_order=['Clpfb','Clpg'],
          exclusions='Illustrative winding substitutions only. No release. No meter compensation. No promise over all turns ratios, losses, saturations, gain and leakage combinations.',
          rows=rows)
    (rm.m.OUT/'tuning.json').write_text(json.dumps(record,allow_nan=False,indent=2)+'\n')


if __name__=='__main__':
    test(Path(sys.argv[1]))
