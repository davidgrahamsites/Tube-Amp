"""Resolve the sub-microsecond edge, then replay the measured sink event with the TI reset model."""
from hashlib import sha256
from unittest.mock import patch
import sys
import edge

_saved=sys.path[:]
try:
    sys.path.insert(0,str(edge.ROOT.parent))
    import rearm
finally:
    sys.path[:]=_saved
sp=rearm.sp
START_NS=500.


def cross(t,y,level,up=False):
    k=next(i for i in range(1,len(t)) if (y[i]>level)==up and (y[i-1]>level)!=up)
    return (t[k-1]+(level-y[k-1])/(y[k]-y[k-1])*(t[k]-t[k-1]))*1e9-START_NS


def short(p,step):
    # Matched ideal lines are pure propagation delays. The output tails below
    # model available charge and a finite low level. They are not transistor models.
    start=START_NS
    end=start+p['ramp_ns']
    deck=f"""Local 5 V fall, charged receiver inputs and command lead
V5 rail 0 PWL(0 {p['hi']} {start}n {p['hi']} {end}n {p['lo']})
Voffset plus rail {p['delta']}
Rtop plus fast {p['top']}
Rbot fast 0 {p['bot']}
Csense fast 0 {p['pf']}p
Iin fast 0 {p['leak']}
Bod demand 0 V=min(1,max(0,({p['threshold']-.020}-v(fast))*1e6))
Tcmp demand 0 sink 0 z0=50 td={p['prop_ns']+p['delay_ns']}n
Rcmp sink 0 50
Cout cmp 0 15p
Bcmp cmp 0 I=3.99m*v(sink)*min(1,v(cmp)/.325)+(1-v(sink))*(v(cmp)-3.366)/30
Bqual q 0 V=min(1,max(0,(.70-v(cmp))*1e4))
Tclr q 0 active 0 z0=50 td=4.1n
Rclr active 0 50
Toc q 0 drain 0 z0=50 td=4.7n
Roc drain 0 50
Rpull rail rst 10200
Rload rst 0 100000
Cload rst 0 {p['load_pf']}p
Bload rst 0 I=40u*min(1,max(0,v(rst)/.30))
Boc rst 0 I=16m*v(drain)*min(1,max(0,v(rst)/.40))
Cpin clr 0 {p['load_pf']}p
Bpin clr 0 I=11.995m*v(active)*min(1,v(clr)/.4)+(1-v(active))*(v(clr)-3.366)/30
.options reltol=1e-6 abstol=1e-13 chgtol=1e-16
.save v(rail) v(fast) v(rst) v(drain) v(clr)
.tran {step}n 2500n 0 {step}n
.end"""
    sp.cmd('destroy all')
    sp.load(deck)
    sp.cmd('run')
    t=sp.vector('time')
    assert t[-1]>2.499e-6,sp.logs[-8:]
    read=lambda n:sp.vector('v('+n+')')
    result=dict(step_ns=step,samples=len(t),digest=sha256(deck.encode()).hexdigest(),
        od_ns=cross(t,read('fast'),p['threshold']-.020),
        floor_ns=cross(t,read('rail'),4.5),clr_ns=cross(t,read('clr'),.7),
        open_drain_on_ns=cross(t,read('drain'),.5,True),rst_ns=cross(t,read('rst'),.7))
    result['reserve_ns']=result['floor_ns']-max(result['clr_ns'],result['rst_ns'])
    assert abs(result['od_ns']-p['overdrive_ns'])<.05
    assert abs(result['floor_ns']-p['floor_ns'])<.01
    return result


def long(source,fine=None):
    # Keep the entire source IC, startup, threshold, ramp, plateau and recovery
    # from the failed case. Add only the parallel sink, leakage and sample knots.
    capture={}
    load=sp.load
    def insert(deck):
        on=(44e6+fine['open_drain_on_ns'])*1e-9
        # Only the original falling instant needs this dense cluster.
        knots=[f'{.044+i*1e-9:.13f} {i%2}' for i in range(1101)]
        grid='\n+ '.join(' '.join(knots[i:i+12]) for i in range(0,len(knots),12))
        network=f"""Vgrid sample 0 PWL({grid})
Rgrid sample 0 1k
Vtake cmd 0 PWL(0 0 {on} 0 {on+1e-10} 1 .047002 1 .047003 0)
Bforce rst 0 I=16m*v(cmd)*min(1,max(0,v(rst)/.4))
Bextra rst 0 I=10u*min(1,max(0,v(rst)/.3))
"""
        cards=deck.replace('.save ',network+'.save ')
        capture['new_digest']=sha256(cards.replace(str(rearm.MODEL),rearm.MODEL.name).encode()).hexdigest()
        return load(cards)
    with patch.object(sp,'load',insert if fine is not None else load):
        r=rearm.fixture(source['vdd'],source['high_V'],source['low_V'],source['ramp_s'],source['step_s'])
    assert r['digest']==source['digest']
    if fine is None:
        assert source==r
    else:
        assert r['reset_by_4p5']
        r.update(capture)
        t,y=sp.vector('time'),sp.vector('v(rst)')
        i=next(i for i,v in enumerate(t) if v>=.044)
        r['fall_ns']=cross(t[i:],y[i:],.7)-44e6+START_NS
        r['grid_ns']=max((b-a)*1e9 for a,b in zip(t,t[1:]) if .044<a<.044001)
        assert r['grid_ns']<1.01 and r['fall_ns']<700.
    return r
