"""Reconcile plate supply screen resistors, independent diode drops and the older screen limits."""
from pathlib import Path
from hashlib import sha256
from itertools import combinations_with_replacement,product
from math import exp,log
import json

ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'evidence'
SIM=ROOT.parent/'simulation'
RAW=515.
DUMPS=tuple(product((1380,1620),(1656,1944)))
RANGES={'fault':(1656,1944),'selected':(1726,1874)}
MAX_DIODE=1.7
SCR=1.95
NEGATIVE=1.
MINCAP=297.e-9


def arrivals(indicated,fraction,digits):
    if not 0<=fraction<1 or min(indicated,digits)<0:
        raise ValueError('Invalid uncertainty')
    # Error stated as a fraction of the reading plus an absolute term.
    lo=indicated*(1.-fraction)-digits
    hi=indicated*(1.+fraction)+digits
    return dict(indicated_ohm=indicated,fraction=fraction,absolute_ohm=digits,
          at_room_ohm=[lo,hi],installed_ohm=[lo*.97,hi*1.03],within=lo>=1782 and hi<=1818)


def combinations(span):
    return [f for n in (1,2) for f in combinations_with_replacement(span,n)]


def exact(feeds,dumps,drops,scr=SCR):
    # Evaluate each steering drop separately. All legs conduct in this static circuit.
    g=sum(1/r for r in feeds)
    m=(sum((RAW-v)/r for v,r in zip(drops,feeds))+scr/sum(dumps))/(1/sum(dumps)+g)
    amps=[(RAW-m-d)/r for d,r in zip(drops,feeds)]
    assert min(amps)>0 and abs(sum(amps)-(m-scr)/sum(dumps))<1e-12
    return dict(drops_V=drops,monitor_V=m,feed_A=amps,highest_pin_V=max(drops)+m+NEGATIVE)


def hot(feeds,dumps):
    rs=1./sum(1./r for r in feeds)
    rd=sum(dumps)
    total=RAW/(rs+rd)
    # With independent diode drops the drop across a single feed resistor
    # can rise as the other diode drop rises. Check all endpoint assignments.
    states=[exact(feeds,dumps,v,s) for v in product((0.,MAX_DIODE),repeat=len(feeds)) for s in (0.,SCR)]
    worst=max(states,key=lambda z:z['highest_pin_V'])
    tied=exact(feeds,dumps,[MAX_DIODE]*len(feeds))
    per=[max(v['feed_A'][i]**2*r for v in states) for i,r in enumerate(feeds)]
    old=(total*rs)**2
    assert all(x>=old/r-1.e-9 for x,r in zip(per,feeds))
    return dict(feeds_ohm=feeds,dump_ohm=dumps,zero_drop_A=total,
         feed_W=per,zero_drop_feed_W=[old/r for r in feeds],
         dump_W=[total**2*r for r in dumps],total_W=RAW*total,
         matched_pin_V=tied['highest_pin_V'],worst=worst,
         conservative_pin_V=RAW-(RAW-SCR)*rs/(rs+rd)+MAX_DIODE+NEGATIVE)


def timing(feeds,start,delay):
    # Assume zero steering drop during charging. Add the full offset at the pin.
    tau=MINCAP/sum(1./r for r in feeds)
    limit=450.-MAX_DIODE-NEGATIVE
    ceiling=RAW-(RAW-start)*exp(-delay/tau)+MAX_DIODE+NEGATIVE
    return dict(feeds_ohm=feeds,tau_s=tau,limit_s=tau*log((RAW-start)/(RAW-limit)),
                delay_s=delay,bound_V=ceiling,below=ceiling<450.)


def validate(data,old):
    hot_rows=old['static_at_515V']
    assert len(hot_rows)==len(data['fault']['cases'])==20
    for a,b in zip(hot_rows,data['fault']['cases']):
        for key,old_key in [('feeds_ohm','feed_ohm'),('dump_ohm','dump_ohm')]:
            assert all(abs(u-v)<1e-8 for u,v in zip(b[key],a[old_key],strict=True))
        assert abs(b['matched_pin_V']-a['upper_pin_to_cathode_V'])<1e-8
        assert abs(b['zero_drop_A']-a['current_A'])<1.e-12
        assert b['worst']['highest_pin_V']<=b['conservative_pin_V']+1.e-10
    for a in old['gate_timing']:
        b,=[r for r in data['fault']['times'] if a['delay_s']==r['delay_s']
                         and tuple(r['feeds_ohm'])==(1656,)*a['feeds']]
        assert abs(a['peak_pin_to_cathode_V']-b['bound_V'])<1.e-8
        assert abs(a['deadline_s']-b['limit_s'])<1.e-10


def main():
    guard=SIM/'screen-guard-drive.json'
    orig=SIM/'screen-resistor-parts.json'
    spec=json.loads(guard.read_text())
    out={}
    for key,span in RANGES.items():
        feeds=combinations(span)
        cases=[hot(r,d) for r in feeds for d in DUMPS]
        vals=[timing(r,spec['raw_for_timing_V'],delta) for r in feeds for delta in
                     (spec['total_delay_s'],100.e-6,200.e-6)]
        assert len(cases)==20 and len(vals)==15
        pin=max(c['worst']['highest_pin_V'] for c in cases)
        ceiling=max(c['conservative_pin_V'] for c in cases)
        watts=max(c['total_W'] for c in cases)
        assert pin<ceiling<450. and max(c['matched_pin_V'] for c in cases)<pin
        assert any(not r['below'] for r in vals if r['delay_s']==100e-6)==(key=='fault')
        assert any(not r['below'] for r in vals if r['delay_s']==200e-6)
        at_design=[q['bound_V'] for q in vals if q['delay_s']==spec['total_delay_s']]
        assert len(at_design)==len(feeds) and max(at_design)<450
        x=dict(cases=cases,times=vals,summary=dict(max_screen_V=pin,static_bound_V=ceiling,
            max_old_pin_V=max(q['matched_pin_V'] for q in cases),max_feed_W=max(max(c['feed_W']) for c in cases),
            max_dump_W=[max(c['dump_W'][i] for c in cases) for i in range(2)],total_W=watts,
            minimum_timing_limit_s=min(q['limit_s'] for q in vals),largest_design_V=max(at_design),
            conditional_shared_K_per_W=(100-60)/watts))
        out[key]=x
        print(key,x['summary'])
    validate(out,json.loads(orig.read_text()))
    tests=[arrivals(r,.002,e) for r,e in ((1785,0),(1786,0),(1814,0),(1815,0),(1786,.5),(1814,.5),(1800,.5))]
    assert [q['within'] for q in tests]==[False,True,True,False,False,False,True]
    assert 1782*.97>1726 and 1818*1.03<1874
    out.update(hardware_verified=False,release=False,guard=spec['total_delay_s'],start_V=spec['raw_for_timing_V'],
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in (orig,guard,Path(__file__))},meter=tests,
        scope='Static pass short with intact feeds and steering paths. Compare independent junction drops. No arcing, cooling or semiconductor qualification.')
    (E/'screen-limits.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':main()
