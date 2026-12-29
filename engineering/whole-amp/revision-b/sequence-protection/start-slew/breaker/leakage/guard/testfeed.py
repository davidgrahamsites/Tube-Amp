"""Run matched faults and adverse trials. Always score from the original fault edge."""
from circuit import feed, final501, one, patch
import numpy as np
sp=feed.sp
original=list(final501.plan())
failures=(87,101,118,119,122,123)

def cases():
    for i,(g,p) in enumerate(original):
        yield i,g,dict(p,edge=.40,tau=17)
def trials():
    for i in failures:
        yield i,'device',dict(original[i][1],device=True,edge=.40,tau=17)
        yield i,'refine',dict(original[i][1],step=10,edge=.40,tau=17)
        yield i,'remove',dict(original[i][1],no_sink=i<110,no_edge=i>110)
    for v in [0.,267.,285.424]:
        for delay in [.70,1,10,20,60]:
            yield int(delay*10),'isolated',dict(v=v,third=True,delay=delay,oc=False,ov=False,gate=361.5,veto=1.06,clamp=True,open='A')
    for i in [87,101]:
        for option in (dict(slope=15000,sat=.0002,cap=100),dict(slope=30000,sat=.0002),dict(rev=80,stage=150,main=150),dict(is_n=200),dict(is_n=5000)):
            yield i,'stress',dict(original[i][1],**option)
    for v in [267.,285.424]:
        for bus in [307,300,295]:
            if bus-v<4:continue
            yield bus,'below',dict(original[123][1],v=v,bus=bus,edge=.4,tau=17)
def choices(p):
    if 'replay' in p:yield dict(p,solver='preset')
    yield p
    yield dict(p,solver='hot')
    yield dict(p,solver='direct')
    for dt in (50,25,10,9):
        if dt<p.get('step',100):yield dict(p,step=dt,solver='preset' if 'replay' in p else 'hot')
def run(p):
    cmd=sp.cmd
    extra={}
    def save(s):
        if s.startswith('save '):
            s+=' v(supply) v(r4hold) v(r4gate3) v(r4read_ref) v(r4auxsource)'
            if p.get('oc',True) and not p.get('no_edge'):s+=' v(delta) v(clean)'
        if s=='destroy all':
            def arr(name):return np.asarray(sp.vector(name))
            def v(n):return arr('v('+n+')')
            try:
                t=arr('time')
                before=(t>=80e-6)&(t<99e-6)
                gs=v('r4gate3')-v('r4auxsource')
                extra.update(min_gate=min(gs[before]),held=min(v('r4hold')[before]),
                    initial=min(v('aftercut')[before]),before_V=min(v('control')[before]),
                    last_hold=v('r4hold')[-1],vs_max=max(v('r4read_ref')),vs_min=min(v('r4read_ref')))
                if p.get('oc',True) and not p.get('no_edge'):
                    idx=np.flatnonzero(v('clean')>.501)
                    extra.update(peak_edge=max(v('delta')),trigger=None if not len(idx) else t[idx[0]]*1e6-100)
            except Exception as e:extra['aborted']=str(e)
        return cmd(s)
    with patch.object(sp,'cmd',save):record=one(p)
    assert 'aborted' not in extra,extra
    assert extra['min_gate']>8 and extra['held']>.95 and extra['before_V']>8,extra
    assert extra['initial']>p.get('bus',550)-5,extra
    return dict(record,**extra)
def ok(r):
    return (r['feed_us'] is not None and 0<=r['feed_us']<=150 and r['worst_uA']<100 and
            r['peak_V']<300 and r['lowest_V']>-2)
def execute(case):
    i,g,p=case
    failures=[]
    for arg in choices(p):
        try:r=run(arg)
        except (AssertionError,ValueError,IndexError) as err:
            failures.append(str(err)[:135]);continue
        return dict(i=i,group=g,errors=failures,**r)
    raise RuntimeError((i,g,failures))
