"""Replace the free-running transmitter with an independently checked request and reply."""
from itertools import product
import watchdog as w
PATTERN=(1,)*3+(0,)*4+(1,)*5+(0,)*4
class Compare:
    def __init__(self):
        self.pending=[None,None]
        self.streak=0
    def tick(self,sent,reply):
        # The sample returns one launch interval later. Allow one more FF for comparison.
        self.pending.append((sent,reply))
        pair=self.pending.pop(0)
        self.streak=min(16,self.streak+1) if pair is not None and pair[0]!=pair[1] else 0
        return self.streak==16

def timed():
    result={}
    for mode in ('zero','one','echo','old_carrier','wrong_rate','replay','veto_blind'):
        delays=[]
        overrides=0
        phases={'old_carrier':16,'wrong_rate':12,'replay':16}.get(mode,1)
        rates=(.36,.40,.44) if mode=='old_carrier' else (.4,)
        duties=(.45,.55) if mode=='old_carrier' else (.5,)
        for tx,clock,duty,phase,ix in product(rates,(1.8,2.,2.2),duties,range(phases),range(16)):
            q=Compare()
            lost=None
            for j in range(-24,48):
                req=PATTERN[(j+ix)%16]
                if j<0 or mode=='veto_blind':ret=1-req
                elif mode=='replay':ret=1-PATTERN[(j+ix+phase)%16]
                elif mode=='old_carrier':ret=float((tx*j/clock+phase/16)%1<duty)
                elif mode=='wrong_rate':ret=int((j+phase)%12<6)
                elif mode=='echo':ret=req
                else:ret=int(mode=='one')
                valid=q.tick(req,ret)
                if j==-1:assert valid
                if j>=0 and not valid and lost is None:lost=(j+1)/clock # include arrival just after a sample
            if lost is None:overrides+=1
            else:delays.append(lost)
        result[mode]=dict(tests=len(delays)+overrides,misses=overrides,max_us=max(delays,default=None))
        if mode in ('replay','veto_blind'):assert overrides==48
        else:assert overrides==0 and max(delays)<11
    return result

def monitor():
    # The receiver challenge and edge timer use independent clocks.
    longest=0
    trials=0
    for freq,watch,phase,offset in product((1.8,2.,2.2),(1.8,2.,2.2),range(16),range(16)):
        timer=w.Counter()
        stop=28+phase/(16*watch)
        first=None
        for j in range(int(50*watch)):
            t=j/watch
            req=PATTERN[(int(min(t,stop)*freq)+offset)%16]
            ok=timer.tick(req)
            if 16<t<stop:assert ok
            if t>=stop and not ok and first is None:first=t-stop
        assert first is not None and first<11
        longest=max(longest,first)
        trials+=1
    # With no clocks after tick 63, both outputs retain the last accepted level.
    timer= w.Counter()
    reply=Compare()
    for j in range(64):
        bit=PATTERN[j%16]
        old_monitor=timer.tick(bit)
        old_reply=reply.tick(bit,1-bit)
    assert old_monitor and old_reply
    for j in range(64,96):
        # Held receivers have no clock edge on which to sample the failed response.
        assert timer.edges==4 and reply.streak==16
    # Freezing the monitor alone leaves the request checker able to detect a bad response.
    assert not all(reply.tick(PATTERN[j%16],0) for j in range(64,96))
    return dict(tests=trials,stopped_clock_max_us=longest,dual_freeze_escapes=True)

def control_replay(sensors):
    rows=[]
    for loss,stage in product(w.NAMES,w.STAGES):
        req_index=0
        q=Compare()
        timer=w.Counter()
        prior=w.old(loss,stage)
        arm=previous=False
        after=[]
        for (_,request,qualified),p in zip(w.SEQ,w.physical(w.MAP[loss]),strict=True):
            healthy=all(p[k]>=r['ready_V']for k,r in sensors['rails'].items())
            win=sensors['bank_windows']
            healthy &= all(win['low']['max_V']+.020<=p[k]<=win['high']['min_V']-.020 for k in ('left','right'))
            for _ in range(64):
                r=PATTERN[req_index%16]
                req_index+=1
                valid=timer.tick(r)&q.tick(r,(1-r) if healthy else 0)
                if not valid:arm=False
            if valid and request and not previous:arm=bool(qualified)
            previous=request
            after.append(arm)
        assert [int(a and b)for a,b in zip(after,prior)]==w.EXPECTED
        rows.append(bool(prior[7] and not after[7]))
    assert len(rows)==140 and sum(rows)==50
    return dict(replayed=len(rows),rescued=sum(rows))

