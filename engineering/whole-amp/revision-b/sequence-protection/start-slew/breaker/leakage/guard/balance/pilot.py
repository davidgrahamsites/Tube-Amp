"""Check the effective series impedance using only current through the reserve shunt."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
E=ROOT/'evidence'
sys.path.insert(0,str(ROOT.parent))
from circuit import a,feed
from run_range import protected,jobs
from testfeed import choices,ok,run
import circuit
from unittest.mock import patch
import numpy as np
sp=feed.sp
OLD=list(jobs())

def probe_nodes(p):
    start=p.get('phase',0)+4.
    delta=p.get('trip',.027)
    period=p.get('period',40)
    hold=p.get('hold',17)
    resistance=p.get('rs',100)
    low=p.get('ron',.6)
    switch=p.get('switch','pulse')
    excitation={'pulse':f'PULSE(1 0 {start}u 50n 50n {hold}u {period}u)','low':'1','high':'0'}[switch]
    return f"""Rp sourcepilot upstream {resistance}
Cbp sourcepilot upstream {p.get('cp',150)}p
Sp sourcepilot upstream bypass 0 BYPASS
.model BYPASS SW(Ron={low} Roff=1T Vt=.5 Vh=.05)
Vpulse bypass 0 {excitation}
Vmeasuretime pwindow 0 PULSE(0 1 {start+10}u 50n 50n 5u {period}u)
* Buffered shunt. A 1 us input pole before the two samples.
Ebufferp pbuf 0 front 0 1
Strack pbuf memoryp bypass 0 TRACK
.model TRACK SW(Ron=100 Roff=1G Vt=.5 Vh=.05)
Rleakp memoryp 0 1G
Choldp memoryp 0 1n
Edifference difference 0 memoryp front 1
Vtripref pthreshold 0 {delta}
Bcompare passpilot 0 V=min(V(difference)-V(pthreshold),V(pwindow)-.5)
Sfaultp triphi triggerp passpilot 0 OVSW
Rfallp triggerp 0 100
Rdelayp triggerp confirm 2k
Cdelayp confirm 0 1n
Sclearp r4hold 0 confirm 0 CLEAR"""
def add(d,p):
    source=next(x for x in d.splitlines() if x.startswith('Vbus upstream '))
    d=a.swap(d,source,source.replace(' upstream ',' sourcepilot '))
    if not p.get('oc',True):
        # The pilot contact follows its low-resistance default on disabled current sensing.
        return a.swap(d,'.end',probe_nodes(dict(p,switch='low')).split('* Buffered')[0].strip()+'\n.end')
    return a.swap(d,'.end',probe_nodes(p)+'\n.end')
def deck(p):
    assert not (p.get("device") and "rs" in p), "Keep the physical sink and pilot resistance separate"
    original=protected(p)
    return add(original,p)
def capture(p):
    cmd=sp.cmd
    ext={}
    def save(s):
        if s.startswith('save '):s+=' v(bypass) v(pwindow) v(difference) v(confirm) v(sourcepilot) v(upstream) v(front)'
        if s=='destroy all':
            def v(k):return np.asarray(sp.vector('v('+k+')'))
            try:
                t=np.asarray(sp.vector('time'))
                before=t<99e-6
                valid=v('pwindow')>.5
                diff=v('difference')
                z=np.flatnonzero(v('confirm')>.501)
                b=v('sourcepilot')-v('upstream')
                watts=b*b/p.get('rs',100)
                ext.update(peak_drop_V=max(abs(b)),energy_J=np.trapezoid(watts,t),prior_W=np.trapezoid(watts[before],t[before])/t[before][-1],
                    prior_peak=max(diff[before&valid]),peak=max(diff[valid]),trip_us=t[z[0]]*1e6-100 if len(z)else None,
                    prior_min=min(v('front')[before]),prior_max=max(v('front')[before]))
            except Exception as exc:ext['issue']=str(exc)
        return cmd(s)
    with patch.object(circuit,'deck',deck),patch.object(sp,'cmd',save):r=run(p)
    assert 'issue' not in ext,ext
    assert min(r['held'],r['min_gate']/8)>.95
    return dict(r,**ext)
def attempt(p):
    errors=[]
    variants=list(choices(p))
    if p.get('step',100)<=25:
        for ns in (8,7,5,6,4.5,4,3.5,3,2.5):
            variants.append(dict(p,solver='preset' if 'replay' in p else 'hot',step=ns))
    for candidate in variants:
        try:
            if p.get('oc',True):result=capture(candidate)
            else:
                with patch.object(circuit,'deck',deck):result=run(candidate)
        except (AssertionError,ValueError,IndexError) as error:
            errors.append(str(error)[:122])
            continue
        return dict(result,errors=errors)
    raise ValueError(errors)

if __name__=='__main__':
    for i in [208,206,197,193,87,101,122,0,150]:
        try:r=attempt(OLD[i][2])
        except Exception as e:print(i,'stop',str(e)[:280],flush=True);continue
        print(i,ok(r),{k:round(float(r[k]),6)if r.get(k)!=None else None for k in ['feed_us','worst_uA','peak_drop_V','prior_peak','peak','trip_us','prior_W','energy_J']},flush=True)
