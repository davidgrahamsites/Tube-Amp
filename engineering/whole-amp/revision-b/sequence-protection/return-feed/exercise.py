"""Exercise the reset edge and independent vetoes at every active state."""
from dataclasses import replace
from copy import copy
from math import inf,nan
from itertools import product
from restart import Frame,Switch,Outputs


def frame(j,**fields):
    return Frame(j*1000,j+1,**(dict(boot=1,power_ok=True,detector_ok=True,request_ok=True,permit_b=True)|fields))


def trace():
    for j in range(543):
        if j<=2:yield frame(j,reset=j==1)
        elif j==3:yield frame(j,arm=True)
        elif j<=504:yield frame(j,settled=True,raw=14.5,va=11.,arm=True)
        elif j<520:yield frame(j,settled=True,raw=14.5,va=11.,arm=True,vp=8.)
        else:yield frame(j,settled=True,raw=14.5,va=11.,vp=14.25,v3=3.12,arm=True)


def clean():
    g=Switch(1,1)
    states={}
    for d in trace():
        result=g.read(d)
        states.setdefault(g.step,(copy(g),d))
        assert result.raw==(d.sequence>=4)
        assert result.en5==(d.sequence>=505)
        assert result.enable==(d.sequence>=541)
    assert list(states)==['off','reset','armed','input','settle','ramp','confirm','enabled']
    return states


def later(d,**changes):
    return replace(d,**(dict(sequence=d.sequence+1,us=d.us+1000)|changes))


def loss(g,m):
    assert g.read(m)==Outputs()
    # A level that remained high through the interruption cannot rearm the switch.
    for i in range(4):
        assert g.read(frame(2100+i,arm=True))==Outputs()
    assert g.read(frame(2104)).step=='off'
    assert g.read(frame(2105,arm=True))==Outputs()
    # Return through an independent cold reset and a new edge.
    for j,step in enumerate(('off','reset','armed','input')):
        assert g.read(frame(2106+j,reset=j==1,arm=j==3)).step==step


def check():
    base=clean()
    tested={}
    for label,(g,d) in base.items():
        cases=[None,{},d,later(d,sequence=0),later(d,sequence=d.sequence+2),
               later(d,us=d.us),later(d,us=d.us+1001),later(d,us=d.us-1)]
        for field in ('raw','va','vp','v3','signal','ramp'):
            for value in (nan,inf,None,'0',True,-.1,16.):
                cases.append(later(d,**{field:value}))
        for name in ('power_ok','detector_ok','request_ok','permit_b','blocked','returned'):
            cases.extend([later(d,**{name:not getattr(d,name)}),later(d,**{name:1})])
        if label in ('input','settle','ramp','confirm','enabled'):
            cases.extend([later(d,arm=False),later(d,reset=True)])
        if label in ('off','reset','armed','input','settle'):
            for name in ('vp','signal','ramp','v3'):
                cases.append(later(d,**{name:.050001}))
            if label in ('off','reset','armed'):
                cases.extend([later(d,va=.051),later(d,raw=.051)])
        if label!='enabled':cases.append(later(d,stopped=False))
        if label in ('settle','ramp','confirm','enabled'):cases.append(later(d,raw=14.499))
        if label in ('ramp','confirm','enabled'):cases.append(later(d,va=10.709))
        if label in ('confirm','enabled'):cases.extend([later(d,vp=14.249),later(d,v3=3.119)])
        for m in cases:
            try:loss(copy(g),m)
            except AssertionError as e:raise AssertionError((label,m)) from e
        tested[label]=len(cases)
    # Exercise retained voltages at boot. A held reset is not an edge.
    cold=0
    for f,voltage,arm,press in product(('raw','va','vp','v3','signal','ramp'),
            (.051,.15,.75,1.6,3.1),(True,False),(True,False)):
        g=Switch(1,1)
        for n in range(3):assert g.read(frame(n,**{f:voltage},arm=arm,reset=press))==Outputs()
        cold+=1
    return dict(challenges=tested,total=sum(tested.values()),held=cold,
                arm_us=3000,first_en5_us=504000,first_enable_us=540000)
