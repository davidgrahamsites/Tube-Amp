"""Edge detector timing model and exact old-sequence differential replay."""
from itertools import product
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
E=D/'evidence'
sys.path.insert(0,str(D.parent))
import dual
BASE=json.loads((D.parent/'evidence/reset.json').read_text())['logic']
NAMES=dual.INPUTS+('adjustable',)
STAGES=NAMES+('combine','clear','q','link')
MAP={'raw':'raw','logic':'logic','reference':'reference','control':'control','mid_low':'low',
     'mid_high':'high','slow_logic':'logic','slow_reference':'reference','slow_control':'control','adjustable':'control'}
SEQ=BASE['stimulus']
EXPECTED=BASE['allowed']
# Guard qualification starts only after four valid alternating edges.
class Counter:
    def __init__(self):
        self.a=self.b=self.old=0
        self.edges=0
        self.age=15
    def tick(self,pin):
        change=self.b!=self.old
        self.a,self.b,self.old=int(pin),self.a,self.b
        self.age=0 if change else min(15,self.age+1)
        if self.age==15:self.edges=0
        elif change:self.edges=min(4,self.edges+1)
        return self.edges==4

def timing():
    # Asynchronous input is sampled twice. Delay to the observing counter is two cycles.
    worst={}
    for tx,rx,duty,phase,skew,mode in product((.36,.4,.44),(1.8,2,2.2),(.45,.55),
              range(16),range(8),('low','high','open','continued','frozen')):
        w=Counter()
        stop=24+skew/(8*rx)
        passed=False
        drop=None
        for j in range(int(45*rx)):
            t=j/rx
            x=(tx*t+phase/16)%1<duty
            if t>=stop:
                if mode=='low':x=False
                if mode=='high':x=True
                # Use up to 3 us for a pulled-down open lead. It can make one final edge.
                if mode=='open' and t>=stop+3:x=False
            if mode!='frozen' or t<stop:
                passed=w.tick(x)
            if 10<t<stop:assert passed
            if t>=stop and not passed and drop is None:drop=t-stop
            if drop is not None:assert not passed
        if mode in ('continued','frozen'):assert drop is None
        else:assert drop is not None and drop<14
        rec=worst.setdefault(mode,dict(cases=0,longest_us=None))
        rec['cases']+=1
        if drop is not None and (rec['longest_us']is None or drop>rec['longest_us']):
            rec.update(longest_us=drop,witness=[tx,rx,duty,phase,skew])
    for stuck in (0,1):
        w=Counter()
        assert not any(w.tick(stuck) for _ in range(64))
    return worst

def old(loss,stage):
    original=dual.INPUTS
    try:
        dual.INPUTS=NAMES
        return dual.path(loss,stage,SEQ)
    finally:dual.INPUTS=original

def physical(name):
    # Separate test vectors applied to the external rails and both physical midpoints.
    healthy=dict(raw=23.08,logic=3.234,reference=2.495,control=4.73,left=1.25,right=1.25)
    bad=dict(healthy)
    if name in ('low','high'):
        bad['left']=bad['right']=1.136 if name=='low' else 1.374
    else:bad[name]=dict(raw=20.703746227,logic=3.11605,reference=2.36495,control=4.52)[name]
    return [bad if fault else healthy for fault,_,_ in SEQ]

def guard(sensors,case,fail=''):
    # One observation per settled input row. Cycle-level latency is checked separately.
    def observe(p):
        ok=all(p[k]>=r['ready_V']for k,r in sensors['rails'].items())
        w=sensors['bank_windows']
        ok &= all(w['low']['max_V']+.020<=p[k]<=w['high']['min_V']-.020 for k in ('left','right'))
        if not ok:
            assert any(p[k]<=r['full_V']for k,r in sensors['rails'].items()) or any(
                p[k]<=w['low']['min_V']-.020 or p[k]>=w['high']['max_V']+.020 for k in ('left','right'))
        return ok
    armed=previous=False
    out=[]
    w=Counter()
    for (_,arm,qualified),inputs in zip(SEQ,physical(case),strict=True):
        live=observe(inputs)
        for tick in range(64):
            pin=live and (tick%5<2)
            if fail=='dc_high':pin=True if not live else pin
            if fail=='dc_low':pin=False if not live else pin
            if fail=='blind':pin=tick%5<2
            valid=w.tick(pin)
            if not valid:armed=False
        if valid and arm and not previous:armed=bool(qualified)
        previous=arm
        out.append(int(armed or fail=='stuck_drive'))
    return out

def replay(sensors):
    masks=[]
    single=0
    count=0
    for loss,stage in product(NAMES,STAGES):
        stuck=old(loss,stage)
        normal=old(loss,None)
        for left,right in ((stuck,normal),(normal,stuck)):
            assert [int(a and b)for a,b in zip(left,right)]==EXPECTED
            single+=1
        oldcommon=[int(l and r) for l,r in zip(stuck,old(loss,stage))]
        def combined(mode):
            return [a*b for a,b in zip(oldcommon,guard(sensors,MAP[loss],mode))]
        assert combined('')==EXPECTED
        count+=1
        if oldcommon[7]:
            masks.append([loss,stage])
            assert combined('dc_high')==combined('dc_low')==EXPECTED
            assert combined('blind')[7] and combined('stuck_drive')[7]
    assert len(masks)==BASE['common_misses']==50 and count==BASE['common_attempts']==140
    assert single==BASE['single']==280
    assert masks==[[k,s]for k in NAMES for s in (k,'combine','clear','q','link')]
    return dict(rows=count,prior_single=single,prior_failures=masks,corrected=len(masks),
          paired_success=count,hidden_faults=len(masks),stuck_final_drive=len(masks),
          dc_high_or_low_cleared=2*len(masks),sequence=SEQ,required=EXPECTED)

def negatives():
    # The edge monitor cannot distinguish an unrelated slower pulse stream from good traffic.
    rows=[]
    for name in ('regular','unrelated','short_gap','long_gap','watch_stalled'):
        w=Counter()
        drops=[]
        permit=False
        for cycle in range(220):
            x=(cycle%5)<2
            if name=='short_gap' and 60<=cycle<66:x=False
            if name=='long_gap' and 60<=cycle<100:x=False
            if name=='unrelated' and cycle>=60:x=(cycle%12)<6
            if name!='watch_stalled' or cycle<60:permit=w.tick(x)
            if cycle>=60 and not permit:drops.append(cycle)
        assert bool(drops)==(name=='long_gap')
        rows.append(dict(name=name,first_missing_tick=drops[0] if drops else None))
    return rows

