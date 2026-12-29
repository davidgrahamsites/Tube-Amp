"""Replay both HC14 input ladders. Bound switch and insertion sequences independently of relay mechanics."""
import json
from math import exp,sqrt,log
from pathlib import Path
from hashlib import sha256
from itertools import product
import xml.etree.ElementTree as ET

REV=Path(__file__).resolve().parents[1]
DEB=REV.parent/'control-switching/results/debounce-input'
CHECKS=DEB/'checks.json'
AFTER=DEB/'after.xml'


def pins():
    rows={}
    for n in ET.parse(AFTER).findall('.//nets/net'):
        pads=[v.get('ref')+'.'+v.get('pin') for v in n.findall('node')]
        for pad in pads:rows[pad]=pads
    paths=['J2.T R301.1','J2.R R311.1','R301.2 SW1.1 R303.1','R311.2 SW2.1 R313.1',
           'R303.2 C301.1 R304.1','R313.2 C311.1 R314.1','R304.2 U1.1','R314.2 U1.3',
           'U1.2 U2.3','U1.4 U2.11','U2.2 U2.6','U2.12 U2.8','U2.5 R331.1',
           'U2.9 R341.1','U1.8 U2.1 U2.13','K1.16 K2.16 Q1.3','K3.16 Q2.3']
    for group in paths:
        assert set(group.split())<=set(rows[group.split()[0]]),group
    return paths


def segment(state,duration,src,r,c,rs,ci,leak):
    # Two exact exponential terms. Keep the slow pole accurate when Ci is very small.
    x,y=state
    a=1/(r*c)+1/(rs*c)+1/(rs*ci)
    b=1/(r*c*rs*ci)
    fast=.5*(a+sqrt(a*a-4*b))
    slow=b/fast
    final=src-leak*(r+rs)
    slope=((x-y)/rs-leak)/ci
    cf=(-slope-slow*(y-final))/(fast-slow)
    cs=y-final-cf
    def v(t):
        return final+cs*exp(-slow*t)+cf*exp(-fast*t)
    def cap(t):
        return v(t)+rs*(leak-ci*(slow*cs*exp(-slow*t)+fast*cf*exp(-fast*t)))
    times=[0.,duration]
    if cf*cs<0:
        turning=log(-fast*cf/(slow*cs))/(fast-slow)
        if 0<turning<duration:times.insert(1,turning)
    return (cap(duration),v(duration)),v,times


def root(v,lo,hi,threshold):
    left=v(lo)<threshold
    for _ in range(40):
        mid=(lo+hi)/2
        if (v(mid)<threshold)==left:lo=mid
        else:hi=mid
    return (lo+hi)/2


def replay(x):
    y=x['initial_V']
    r=x['thevenin_ohm']
    rs=x['Rseries_ohm']
    leak=x['leak_A']
    start=(y+leak*rs,y)
    final=x['final_V']+leak*(rs+r)
    _,v,_=segment(start,.2,final,r,x['C_F'],rs,x['Cinput_F'],leak)
    return abs(root(v,0.,.2,x['threshold_V'])-x['after_s'])


def trace(parts,sequence):
    supply,rp,rd,rf,c,rs,ci,leak,lower,upper=parts
    state=(supply-leak*(rp+rd),supply-leak*(rp+rd+rs))
    t=0.
    active=False
    rising=[]
    falling=[]
    for button,ms in sequence:
        rail=supply if not button else 0. if button&1 else supply*rf/(rp+rf)
        r=rd+(rp if not button else 0. if button&1 else rp*rf/(rp+rf))
        state,v,times=segment(state,ms/1000,rail,r,c,rs,ci,leak)
        for a,b in zip(times,times[1:]):
            if not active and v(a)>lower>=v(b):
                active=True
                rising.append(t+1000*root(v,a,b,lower))
            elif active and v(a)<upper<=v(b):
                active=False
                falling.append(t+1000*root(v,a,b,upper))
        t+=ms
    return rising,falling,active


def events(button):
    yield 'normal',[(button,80),(0,100)]
    yield 'bounce',[(button,2),(0,2),(button,1),(0,1),(button,80),(0,2),(button,2),(0,100)]
    yield 'overlap',[(button,70),(3,20),(3-button,80),(0,100)]
    yield 'release then press',[(button,70),(0,100),(3-button,80),(0,100)]
    yield 'brief short',[(button,5),(0,100)]
    yield 'insertion',[(button,25),(0,100)]
    yield 'repeated short',[(button,25),(0,25),(button,25),(0,100)]
    yield 'held at 200 ms',[(button,250)]
    yield 'stuck until stop',[(button,250),(3,70),(button,250)]


def analyze():
    records=json.loads(CHECKS.read_text())['timing_cases_data']
    err=max(map(replay,records))
    assert len(records)==1536 and err<1.e-8,err
    collected={}
    for name in ('panel','foot'):
        for label,seq in events(1 if name=='panel' else 2):
            points=[]
            for p in product((4.75,5.25),(9900,10100),(14850,15150),(990,1010),
                    (.8e-6,1.2e-6),(9800,10200),(10e-12,50e-12),(-1.e-6,1.e-6),
                    ((.9,2.),(.9,4.2),(2.6,2.9),(2.6,4.2))):
                parts=(*p[:-1],*p[-1])
                rising,falling,active=trace(parts,seq)
                points.append(dict(inputs=parts,clock_ms=rising,off_ms=falling,held=active))
            counts=[len(q['clock_ms']) for q in points]
            high=max(points,key=lambda q:len(q['clock_ms']))
            low=min(points,key=lambda q:len(q['clock_ms']))
            start=[q['clock_ms'][0] for q in points if q['clock_ms']]
            collected[name+' '+label]=dict(count=len(points),ms=seq,edges={str(i):counts.count(i) for i in sorted(set(counts))},
                first_ms=[min(start),max(start)] if start else [],held=sum(q['held'] for q in points),first=low,last=high)
    for origin in ('panel','foot'):
        assert list(collected[origin+' normal']['edges'])==['1']
        assert list(collected[origin+' overlap']['edges'])==['1']
        assert list(collected[origin+' release then press']['edges'])==['2']
    # Test two independent latches. Sweep all four initial states and all relative arrival orders.
    states=[]
    for ch,rev,offset in product((0,1),(0,1),(-1.,0.,1.)):
        for reset in (False,True):
            ordered=sorted([(100,'channel'),(100+offset,'reverb')])
            values={'channel':ch,'reverb':rev}
            for _,k in ordered:values[k]^=1
            if reset:values={'channel':0,'reverb':0}
            assert values==dict(channel=0 if reset else 1-ch,reverb=0 if reset else 1-rev)
            states.append(dict(ch=ch,rev=rev,delta_ms=offset,clear_after=reset,final=values))
    return dict(hardware_verified=False,baseline=sha256(AFTER.read_bytes()).hexdigest(),inputs=sha256(CHECKS.read_bytes()).hexdigest(),
        paths=pins(),control_count=len(records),max_error_s=err,sequences=collected,states=states,
        method='Use the archived switch pin groups. Model a two-capacitor network with constant leakage and four ordered falling/rising threshold pairs. 1 means a closed panel contact and 2 a closed footswitch. 3 closes both. Release can rearm only after a rising input threshold. The last table uses ideal clocks on separate latch sections and an optional subsequent clear. No metastability, cable bounce waveform or below-range behavior is assumed.')


if __name__=='__main__':
    d=analyze()
    for name,w in d['sequences'].items():print(name,w['edges'],w['held'])
    print('replay',d['max_error_s'])
    (REV/'evidence/commands.json').write_text(json.dumps(d,indent=1,allow_nan=False)+'\n')
