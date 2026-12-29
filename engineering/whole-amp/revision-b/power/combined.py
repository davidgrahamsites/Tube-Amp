"""Re-rate the integrated control network. Keep the earlier 680 nF references unchanged."""
from pathlib import Path
from unittest.mock import patch
import sys
import json
import rating as r
import playing as p

NET=p.net
PROBE=p.capture

# C22 in pF, capacitor across R31 in pF, series stop on RV9, and series RC on the fixed tap.
OPTIONS=dict(a=(270,18,10000,5.6,2200),b=(270,22,10000,5.6,2200),original=(47,0,0,0,0))


def control(d):
    pair="""CblockA CL_P1 grade_half 220n
CblockB grade_half tone_feed 220n
Rgrade1 CL_P1 grade_a 11meg
Rgrade2 grade_a grade_half 11meg
Rgrade3 grade_half grade_b 11meg
Rgrade4 grade_b 0 11meg
Cgrade grade_half 0 10p"""
    assert d.count('Rreturn tone_feed 0 10meg')==1
    return p.parallel.change(d,'Cblock CL_P1 tone_feed 680n',pair)


def amended(folder,line,option=None):
    pi,fb,stop,rval,nf=OPTIONS[option]
    d=control(NET(folder,line))
    d=p.parallel.change(d,'C22 PI_P1 PI_P2 4.7e-11',f'C22 PI_P1 PI_P2 {pi}p')
    if stop:d=p.parallel.change(d,'RV9A PRES_TOP 0 12500.0',
                f'RV9A PRES_TOP pend 12500.0\nRstop9 pend 0 {stop}')
    parts=[]
    if fb:parts.append(f'Cfb OT_4 NFB_NODE {fb}p')
    if nf:parts+= [f'Rsnub OT_4 snub {rval}',f'Csnub snub 0 {nf}n']
    else:parts+=['Rdummy snub 0 1meg']
    assert d.count('\n.end\n')==1
    return d.replace('\n.end\n','\n'+'\n'.join(parts)+'\n.end\n')


def capture(t,w,end,frequency):
    import numpy as np
    z=PROBE(t,w,end,frequency)
    stop=t>=end-.1
    x=t[stop]
    def rms(v):
        return float(np.sqrt(np.trapezoid(v*v,x)/(x[-1]-x[0])))
    dv=w['ot_4'][stop]-w['snub'][stop]
    z['control']=dict(half_V=float(np.trapezoid(w['grade_half'][stop],x)/(x[-1]-x[0])),
        tap_Vrms=rms(w['ot_4'][stop]),damper_Vrms=rms(dv))
    z['tail']['grade_half']=float(w['grade_half'][-1])
    return z


def trial(folder,line,key,v0=0):
    origin=p.m.OUT/f'playing-{line}.json'
    fixture=json.loads(origin.read_text())
    target=p.m.OUT/f'combined-{key}-{line}.json'
    reference=fixture['runs'][-1]
    drive=v0 or reference['input_mVpk']
    start=p.next_seed(reference)
    start['grade_half']=start['cl_p1']/2
    cost=2.7 if line in (108,198) else 5.
    trials=[]
    for _ in range(7):
        a=p.analyze(folder,line,drive,start,128,loop=key)
        trials.append(a)
        if abs(r.power(a)-25)<.015:
            b=p.analyze(folder,line,drive,start,256,loop=key)
            trials.append(b)
            checks=r.assess(a,b)
            if checks['meets_25W']:break
            a=b
        if len(trials)>1:
            last=next((u for u in reversed(trials[:-1]) if abs(u['input_mVpk']-drive)>.001),None)
            if last:
                est=(r.power(a)-r.power(last))/(drive-last['input_mVpk'])
                if .5<est<10:cost=est
        drive+=max(-.8,min(.8,(25.-r.power(a))/cost))
        assert 2<drive<18
        start=p.next_seed(a)
    else:raise RuntimeError([r.power(t) for t in trials])
    spec=OPTIONS[key]
    final=b['steady_winding_sensor']['control']
    z=dict(hardware_verified=False,controls=spec,reference=reference['applied_deck_sha256'],line_V=line,
          scope='Two 220 nF capacitors, four 11 megohm resistors and 10 megohm bleed. Quiet tank. The RV9 setting is half. 20 dB averaged bridge, matched 8 ohm resistor, 1 kHz. Use as an output rating change, not a check of the actual winding or protection response.',
          checks=checks,drive_mVpk=drive,measured_model=final,
          damper_W=final['damper_Vrms']**2/spec[3] if spec[3] else None,runs=trials)
    print('combined',line,drive,checks,z['damper_W'],flush=True)
    target.write_text(json.dumps(z,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':
    more=tuple(n for n in ('grade_half','ot_4','snub') if n not in p.LATE+p.rated.NODES)
    with patch.object(p,'net',amended),patch.object(p,'capture',capture),patch.object(p,'LATE',p.LATE+more):
        for s in sys.argv[3:]:
            args=s.split(':')
            trial(Path(sys.argv[1]),float(args[0]) if '.' in args[0] else int(args[0]),sys.argv[2],*map(float,args[1:]))
