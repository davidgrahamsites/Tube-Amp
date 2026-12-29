"""Propagate bounded J2, VA, VP and V3 startup values into the arm logic."""
from math import exp,ceil
from restart import Frame,Switch
from boundary import WHOLE,get
from itertools import product
from charge import CVA,VA_STEADY,RVA


def start(d):
    initial=1000
    ramp_us=d['source_V']*1000/d['V_ms']
    end=initial+1000*ceil(ramp_us/1000)
    assert end-initial<=100000
    vp_time=0
    live=0
    debt=d['startup_uC']
    ready=None
    guard=Switch(1,1)
    samples={}
    trust=dict(boot=1,power_ok=True,detector_ok=True,request_ok=True,permit_b=True)
    sec=d['source_V']
    va_final=sec-1.25-RVA[1]*VA_STEADY*.001
    dv_s=1000*d['uA']/(d["nF"]*d['n']*d['factor'])
    peak=sec-.25
    prev=0.
    for j,reset in enumerate((False,True,False)):
        assert not guard.read(Frame(j,j+1,reset=reset,**trust)).enable
    for t in range(1000,10000000,1000):
        raw=sec*min(1.,max(0.,(t-initial)/ramp_us))
        va=va_final*(1-exp(-max(0,t-end)*1e-6/(RVA[1]*CVA)))
        vp=0. if not vp_time else min(peak,max(0.,(t-vp_time-d['extra_us'])*1e-6*dv_s))
        # A left rectangle gives a lower bound on charge from a rising VP.
        available=max(0.,(prev-4.8)*1000*d['usable']/5151-d['load_mA'])
        debt=max(0.,debt-available)
        prev=vp
        if not debt and not ready:ready=t
        m=Frame(t,t//1000+3,raw=raw,va=va,vp=vp,v3=3.12 if ready else 0.,
                reset=False,arm=True,settled=t>=end,**trust)
        a=guard.read(m)
        if a.step not in samples:samples[a.step]=(guard.last,a)
        if a.en5 and not vp_time:vp_time=t
        if a.enable:
            live=t
            break
        if a.step=='locked':break
    ok=1e3*(peak-4.8)*d['usable']/5151>d['load_mA']

    return dict(gate_us=vp_time,end_us=end,ready_us=ready,enable_us=live,
                peak_V=peak,margin_mA=1e3*(peak-4.8)*d['usable']/5151-d['load_mA'],
                condition=ok,step=a.step),samples


def settings(state,nF,copies,upper):
    data=get(WHOLE/'revision-b/return-control/evidence/fault.json')['variants']['two']['power']
    c=data['V3_max_cap_uF']
    g=state['guard']
    draw=data['V3_feed_mA']+g['added_V3_uA']*.001+g['sink_mA']
    counts=range(copies-(2 if nF==27 else 1),copies+1)
    for raw,edge,n,scale,amps,lag,frac in product((14.5,15.75),(2.,14.),counts,
            (.5,upper),(1.15,3.66),(0,250000),(.60,.75,1.)):
        yield dict(source_V=raw,V_ms=edge,n=n,nF=nF,factor=scale,uA=amps,extra_us=lag,
                usable=frac,startup_uC=c*3.4+4.8*1.2,load_mA=draw)


def evaluate(state,nF,copies,upper):
    cases=[]
    for d in settings(state,nF,copies,upper):
        r,_=start(d)
        assert r['gate_us']-r['end_us']>=500000
        assert r['condition']==(d['usable']>=.75)
        if r["enable_us"]:
            assert r["condition"]
            assert r['enable_us']-r['ready_us']>=20000
        else:
            assert r['step']=='locked'
        cases.append(d|r)
    assert len(cases)==(288 if nF==27 else 192)
    accepted=[x for x in cases if x['enable_us']]
    return dict(nF=nF,copies=copies,upper=upper,settings=len(cases),started=len(accepted),
        timed_out=sum(r["condition"] and not r["enable_us"] for r in cases),
        held=len(cases)-len(accepted),
        wait_max_ms=max(x['enable_us']-x['gate_us'] for x in accepted)*.001,
        latest_ms=max(x['enable_us'] for x in accepted)*.001,
        minimum_margin_mA=min(x['margin_mA'] for x in accepted),
        worst_load_mA=cases[0]['load_mA'],startup_uC=cases[0]['startup_uC'],cases=cases)
