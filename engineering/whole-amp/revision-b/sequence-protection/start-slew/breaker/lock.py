"""Check return of drive while the slow arm is settling."""
import json,sys
from unittest.mock import patch
import arm as h
from paired import params
original=h.net

def wired(p):
    # A separate power-good return must latch an open path before gate proof is valid.
    d=original(p)
    d=d.replace('Bpresent3 present 0 V=1\n','Bpresent3 present 0 V=1-V(broken)\n')
    start=p['loss']
    end=start+p.get('length',300)
    extras=f"""Vbreak broken 0 PWL(0 0 {start}u 0 {start+.01}u 1 {end}u 1 {end+.01}u 0)
Rcheck broken badlink 7214
Ccheck badlink 0 1n"""
    if p['feedback']:extras+='\nSfdbk hold 0 badlink 0 CLEAR'
    return d.replace('.end',extras+'\n.end')

def jobs():
    for cap in [8,10]:
        for drive in (9.4,11):
            base=params(cap_nF=cap,bleed_ohm=8610.,sense_R=25.2,gate_ohm=142.5,limit=2.,pull_open=True,
                boot=True,ramp=500,drive=drive,load=1.5)
            for loss in (20,100,450,700):
                for fb in (True,False):
                    yield dict(base,loss=loss,feedback=fb)
            yield dict(base,loss=100,feedback=True,length=2)
            yield dict(base,loss=100,feedback=True,length=10)

if __name__=='__main__':
    rows=[]
    with patch.object(h,'net',wired):
        for p in jobs():
            d=h.run(p)
            print(p['loss'],p['feedback'],p.get('length'),round(d['veto'],4),round(d['latch'],3),flush=True)
            rows.append(d)
    dest=h.E/'lock.json'
    if sys.argv[-1]=='--save':dest.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
    assert rows==json.loads(dest.read_text())
