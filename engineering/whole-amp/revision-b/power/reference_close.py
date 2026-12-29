"""Recheck the two delayed references without ideal step engagement.
The timing, clamp law and transistor models are diagnostic assumptions.
"""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import sys
import numpy as np

import startup
import models as m
import finite
import preamp_switch as switch


def probes(job):
    t=np.asarray(m.sp.vector('time'))
    after=t>=7.
    t=t[after]
    def v(node):
        return np.asarray(m.sp.vector(node))[after]
    out=v('v(pre)')
    results={}
    for n in ('1','2'):
        pin='gref' if n=='1' else 'gref2'
        dv=v('v(xpre.'+pin+')')-out
        i=v('i(v.xpre.vza'+n+')')
        assert np.all(np.isfinite(i)) and np.all(np.isfinite(dv))
        peak=np.argmax(abs(i))
        results[n]=dict(peak_at_s=float(t[peak]-7),peak_signed_A=float(i[peak]),
            at_peak_V=float(dv[peak]),max_V=float(dv.max()),min_V=float(dv.min()),
            max_A=float(i.max()),min_A=float(i.min()),peak_abs_W=float(max(abs(i*dv))),
            peak_positive_W=float(max(i*dv)),positive_energy_J=float(np.trapezoid(np.maximum(i*dv,0.),t)),
            negative_charge_C=float(np.trapezoid(np.maximum(-i,0.),t)))
    return results


def run_one(folder,line,stray,rise,knee,lane='both',dt=20e-6):
    base=startup.modify
    analyze=startup.analyze
    desc=dict(line=line,late=.05,end=7.12,step=dt)
    if lane!='both':desc['lane']=lane
    if stray!=1:desc['stray']=stray
    if knee!=25.4:desc['knee']=knee
    key=dict(job=desc,rise=rise,code={p.name:sha256(p.read_bytes()).hexdigest() for p in
        (Path(__file__),Path(m.__file__),Path(finite.__file__),Path(switch.__file__),
         Path(startup.__file__),folder/'us1m')})
    path=folder/('refclose-'+sha256(json.dumps(key).encode()).hexdigest()[:18]+'.json')
    if path.exists() and (x:=json.loads(path.read_text()))['key']==key:return x
    def modify(d,j):
        d=base(d,j)
        if rise:d=finite.finite(d,rise)
        d=m.replace_card(d,'Vcmd','Vcmd cutcmd 0 PWL(0 0 7 0 7.002 1)')
        return switch.ramp(d)
    def collect(out,request,stop,hz):
        analyze(out,request,stop,hz)
        out['signed_clamps']=probes(desc)
    print('run',line,stray,rise,knee,lane,dt,flush=True)
    with patch.object(startup,'modify',modify),patch.object(startup,'analyze',collect):
        row=startup.run(desc,folder/'us1m')
    for n,r in row['signed_clamps'].items():
        assert abs(abs(r['peak_signed_A'])-row['gate_clamps'][n]['peak_abs_A'])<1.e-6
        assert abs(r['positive_energy_J']-row['gate_clamps'][n]['energy_J'])<1.e-6
    x=dict(key=key,read=row)
    path.write_text(json.dumps(x,allow_nan=False))
    print('peaks',[r['peak_signed_A'] for r in row['signed_clamps'].values()],
           row['regulator']['peak_abs_A'],row['regulator']['peak_abs_V'],flush=True)
    return x


def run(folder):
    jobs=[(235.4,2.,r,25.4) for r in (0.,1e-6,10e-6,25e-6)]
    jobs+=[(132,1.,r,25.4) for r in (0.,10e-6)]
    jobs+=[(235.4,2.,10.e-6,v) for v in (20.,22.8,25.6,28.1)]
    jobs+=[(235.4,2.,10.e-6,28.1,lane) for lane in ('XREF','XREF2')]
    jobs+=[(235.4,2.,10.e-6,25.4,'both',5e-6)]
    results=[run_one(folder,*args) for args in jobs]
    compare=json.loads((m.OUT/'ramped-start.json').read_text())['rows']
    for ix,old in [(0,9),(4,7)]:
        a=results[ix]['read']
        b=compare[old]
        assert a['net_sha256']==b['net_sha256']
        assert abs(a['gate_clamps']['1']['peak_abs_A']-b['gate_clamps']['1']['peak_abs_A'])<.00001
    doc=dict(hardware_verified=False,release=False,scope='Delay 50 ms from the preamp command. Compare the ideal switch with explicitly shaped conductance on the delayed reference. Assumed shunt knees 20 through 28.1 V. The sensitivity values do not rate a zener or predict actual startup.',
             cases=results)
    (m.OUT/'ref-engagement.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
