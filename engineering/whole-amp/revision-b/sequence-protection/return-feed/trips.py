"""Run the same reduced transient for a grid of component limits and delays."""
import sys,json
from boundary import WHOLE,inputs,E
from itertools import product
from hashlib import sha256
from detection import evaluate
from optical import deck
import numpy as np


def points(s):
    delays=(10,20,50,70) if s["threshold"]["setting_us"]==10 else (50,70,100)
    for short,rail,tol,volts,edge,lag,gate,cap in product(
        (False,True),(14.25,15.75),(.99,1.01),(0.,6.),
        ('low_mV','high_mV'),delays,(150,250),(8,15)):
        yield dict(bypass=short,rail_V=rail,R_ohm=4.7*tol,bank_ohm=(s['opens'][0]['series_ohm']-4.7)*tol,
                   forward_V=volts,trip_mV=s['threshold'][edge],delay_us=lag,clamp_ohm=gate,nF=cap,
                   rest_A=(s['other_mA']+s['guard_ceiling_mA'])/1000,path_A=s['opens'][0]['maximum_mA']/1000)


def run(d):
    sys.path.insert(0,str(WHOLE/'tools'))
    try:
        import spice_runtime as sp
    finally:
        sys.path.pop(0)
    net=deck(d)
    sp.logs.clear()
    sp.load(net)
    sp.cmd('save i(vraw) v(iref) v(sensed) v(run) v(mem) v(read) v(delayed)')
    sp.cmd('tran .1u 800u 0 .1u uic')
    def read(k):return np.array(sp.vector(k))
    t=read('time')*1e6
    assert abs(t[-1]-800)<1.e-4 and np.all(np.diff(t)>0),(t[-1],sp.logs[-8:])
    assert np.max(np.diff(t))<.101
    i=-read('i(vraw)')*1e3
    v=read('v(run)')
    q=read('v(mem)')
    edge=read('v(read)')
    dl=read('v(delayed)')
    def first(a):return float(t[a][0])if np.any(a) else None
    block=first(v<.24)
    result=dict(hash=sha256(net.encode()).hexdigest(),points=len(t),max_mA=float(max(i)),
            before_mA=float(max(i[t<99])),last_mA=float(max(i[t>580])),
            detector_us=first(edge>.5),delayed_us=first(dl>.5),latched_us=first(q>.5),
            block_us=block,low_V=float(max(v[t>580])),mem=float(min(q[t>580])),
            recovery_us=block-100 if block else None)
    sp.cmd('destroy all')
    sp.cmd('remcirc')
    return result


def verify(d,r,s):
    assert r['hash']==sha256(deck(d).encode()).hexdigest() and r['points']>7900
    assert r['before_mA']<s['steady_limit_mA'] and r['last_mA']<s['steady_limit_mA']
    if d['bypass']:
        assert 100.<=r['detector_us']<100.11 and r['mem']>.99 and r['low_V']<.05
        assert abs(r['delayed_us']-r['detector_us']-d['delay_us'])<.15
        assert r['delayed_us']<=r['latched_us']<=r['block_us']
        assert r['max_mA']<=s['bounds_mA']['while_tripping']
        assert r['last_mA']<=s['bounds_mA']['after_block']
        assert (r['recovery_us']<90)==(d['delay_us']<=70),r
    else:
        assert r['detector_us'] is None and r['block_us'] is None and r['latched_us'] is None
        assert r['max_mA']<s['steady_limit_mA'] and r['mem']<.01


def report(s,records):
    items=list(points(s))
    delays=sorted(set(d["delay_us"] for d in items))
    assert len(items)==len(records)==128*len(delays)
    for d,r in zip(items,records):
        verify(d,r,s)
    outputs=[]
    for delay in delays:
        tr=[r for d,r in zip(items,records)if d['bypass'] and d['delay_us']==delay]
        outputs.append(dict(delay_us=delay,blocked=len(tr),worst_us=max(t['recovery_us'] for t in tr),
                       below90=sum(t['recovery_us']<90 for t in tr),
                       peak_mA=max(t['max_mA'] for t in tr),after_mA=max(t['last_mA'] for t in tr)))
    return outputs


if __name__=='__main__':
    assert __debug__
    assert set(sys.argv[1:])<={'--fast','--run'}
    fast='--fast' in sys.argv
    s=evaluate(inputs(),fast)
    path=E/('fast.json' if fast else 'optical.json')
    if '--run' in sys.argv:
        rows=[]
        for d in points(s):
            r=run(d)
            verify(d,r,s)
            rows.append(r)
            if len(rows)%64==0:print('ran',len(rows),flush=True)
        report(s,rows)
        path.write_text(json.dumps(rows,sort_keys=True,indent=1,allow_nan=False)+'\n')
    print(report(s,json.loads(path.read_bytes())))
