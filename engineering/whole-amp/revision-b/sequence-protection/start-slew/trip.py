"""Screen a 297.4 V trip with a shorted preamp path. Force drive low in a charged fault."""
from hashlib import sha256
import json
import math
import numpy as np
import deck
from isolated import E,FAST
sp=deck.original.m.sp
OUT=E/'trip.json'
TRIP=297.4
LINE=550
R=646
CAP=45e-6

def bound(us):
    return LINE-(LINE-TRIP)*math.exp(-us*1e-6/(R*CAP))+LINE*1e-9/CAP

def jobs():
    for law in ('fet',1,3):
        for fault in ('none','sinkOpen','senseShort','bothOpen'):
            yield dict(FAST,law=law,cap=39.6e-9,fault=fault)

def circuit(p):
    raw=f"""Fault at the trip threshold
.options reltol=1e-5 abstol=1e-10 vntol=1e-7 method=gear maxord=2 itl4=150
Vbus screen 0 {LINE}
Vsw screen cb482sw 0
Vcmd cutcmd 0 0
Scut cb482sw aftercut cutcmd 0 switch_pre
Cstray screen aftercut 1n
Rfeed aftercut held {R}
Vheld held 0 {TRIP}
.end
"""
    d=deck.gate(raw,p)
    cmd,=[s for s in d.splitlines() if s.startswith('Vcmd ')]
    if p.get('backup'):
        assert p['fault']=='bothOpen'
        # Allocate a total of 105 ohms, including the idealized controlled contact.
        # Local control and return float with aftercut. Driver remains high throughout.
        standby="""Vcmd drive 0 11
Vfault backup 0 PWL(0 0 10u 0 10.01u 1)
Sbackup control bottom backup 0 SHUNT
Rbackup bottom 0 104.5
.model SHUNT SW(Ron=.5 Roff=1T Vt=.5 Vh=.02)"""
        return deck.swap(d,cmd,standby)
    return deck.swap(d,cmd,'Vcmd drive 0 PWL(0 11 10u 11 10.01u 0)')

def trial(p):
    d=circuit(p)
    try:
        sp.logs.clear()
        sp.load(d)
        sp.cmd('save v(control) v(aftercut) v(sense) i(vsw) i(vheld)')
        sp.cmd('tran 50n 2.01m 0 50n')
        def read(k):
            a=np.asarray(sp.vector(k))
            assert np.all(np.isfinite(a))
            return a
        t=read('time')-10e-6
        assert t[-1]>=.002-1.e-9 and np.all(np.diff(t)>0),sp.logs[-6:]
        ch=read('i(vsw)')
        port=read('i(vheld)')
        assert max(abs((read('v(aftercut)')-TRIP)/R-port))<1e-7
        pk=np.max(np.maximum(ch*(LINE-read('v(sense)')),0))
        on=np.flatnonzero((t>=0)&(np.abs(ch)>=.0001))
        last=on[-1]+1
        off=float(t[last]*1e6) if last<len(t) else None
        return dict(case=p,sha256=sha256(d.encode()).hexdigest(),samples=len(t),
                drive_low_to_100uA_us=off,switch_peak_W=float(pk),on_A=float(ch[0]),
                current_150us_A=float(np.interp(.00015,t,ch)),current_end_A=float(ch[-1]))
    finally:
        sp.cmd('destroy all')

if __name__=='__main__':
    rows=[trial(p) for p in jobs()]
    OUT.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
    for row in rows:print(row['case']['law'],row['case']['fault'],row['drive_low_to_100uA_us'],row['current_150us_A'],row['switch_peak_W'])
    print(bound(150),bound(450))
