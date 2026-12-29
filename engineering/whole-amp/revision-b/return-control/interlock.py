"""Ordered gate netlist and deterministic reset event model. Time in milliseconds."""
from itertools import product

# AND/OR pin pairs are (1,2)->3, (4,5)->6, (9,10)->8, (12,13)->11.
# HCS14 inverter pin pairs are (1,2),(3,4),(5,6),(9,8),(11,10),(13,12).
INV=(('E','NE'),('Mwire','NM'),('Pwire','NP'),('STOP','OK'),('NM','M'),('NP','P'))
OR=(('R0','OFF','V0'),('R1','MP_OFF','V1'),('R2','NP','V2'),('R3','NP','V4'))
AND=(('NM','NP','MP_OFF'),('NE','MP_OFF','OFF'),('OK','V0','MR0'),('R0','E','EN'),
    ('EN','V1','MR1'),('R1','M','H1'),('H1','V2','MR2'),('R2','V4','MR3'),
    ('OK','EN','H2'),('H2','R1','SINK'),('R2','R1','G7'),('R2','M','G8'),
    ('OK','R0','DISCHARGE_RELEASE'),('R3','P','H3'),('R2','SINK','H4'),('H3','H4','PLAY'))
DELAYS=((180.,420.),(180.,420.),(12.,28.),(12.,28.))
ALL=tuple(product((False,True),repeat=4))
ZERO=(False,)*4

def gates(u,r):
    e,m,p,ok=u
    s=dict(E=e,Mwire=m,Pwire=p,STOP=not ok)
    s.update({'R'+str(i):v for i,v in enumerate(r)})
    for x,y in INV:s[y]=not s[x]
    for a,b,y in AND[:2]:s[y]=s[a]and s[b]
    for a,b,y in OR:s[y]=s[a]or s[b]
    for a,b,y in AND[2:]:s[y]=s[a]and s[b]
    s['AUDIO']=s['SINK'] and s['G7'] and s['G8']
    return s

def requested(u,r):
    s=gates(u,r)
    return tuple(s['MR'+str(i)]for i in range(4))

def direct(u,r):
    e,m,p,ok=u
    a,b,c,d=r
    return (ok and(a or not(e or m or p)),a and e and(b or not(m or p)),
            b and m and(c or not p),c and(d or not p))

def clear(u,r):
    # Resolve all falling resets to a fixed point before starting any delay.
    for _ in range(5):
        q=tuple(a and b for a,b in zip(r,requested(u,r),strict=True))
        if q==r:return r
        r=q
    raise AssertionError('reset did not settle')

def run(events,delay):
    active=ZERO
    left=[None]*4
    rows=[]
    now=0.
    for duration,u in events:
        end=now+duration
        while True:
            active=clear(u,active)
            req=requested(u,active)
            assert req==direct(u,active)
            for i in range(4):
                if not req[i] or active[i]:left[i]=None
                elif left[i] is None:left[i]=now+delay[i]
            state=gates(u,active)
            rows.append(dict(ms=round(now,6),input=digits(u),ready=digits(active),
                    asserted=' '.join(x for x in ('EN','SINK','AUDIO','PLAY','DISCHARGE_RELEASE')if state[x])))
            next_at=min((n for n in left if n is not None),default=float('inf'))
            if next_at>=end:break
            active=tuple(v or left[i]==next_at for i,v in enumerate(active))
            now=next_at
        now=end
    return rows

def digits(u):return ''.join(str(int(i))for i in u)

def trials():
    off=(0,0,0,1);enable=(1,0,0,1);verify=(1,1,0,1);play=(1,1,1,1);trip=(1,1,1,0)
    arm=[(501,off),(501,enable),(81,verify),(100,play)]
    return dict(valid=arm,closed_start=[(2500,play)],early_play=arm[:2]+[(501,play)],
        interrupted=arm+[(1,trip),(3000,play)],missed=arm+[(2500,play)],
        fresh_arm=arm+[(1,trip),(2500,play)]+arm,
        bounce=arm+[(1,trip),(151,off),(1,play),(151,off),(1000,play)],
        lost_E=arm+[(3,(0,1,1,1)),(1000,play)],lost_M=arm+[(3,(1,0,1,1)),(1000,play)],
        lost_P=arm+[(100,verify)],early_M=arm[:1]+[(800,verify)],
        early_P=arm[:2]+[(4,verify),(800,play)],
        short_arm=arm[:1]+[(150,enable),(1000,verify)],
        missing_monitor=[(1000,(0,0,0,0)),(1000,play)])

def audit():
    truth=[]
    for u,r in product(ALL,repeat=2):
        assert requested(u,r)==direct(u,r)
        q=clear(u,r)
        x=gates(u,q)
        assert not x['AUDIO'] or x['SINK'] and x['M']
        assert not x['PLAY'] or x['AUDIO'] and x['P']
        if not u[-1]:assert q==ZERO and not x['SINK'] and not x['DISCHARGE_RELEASE']
        if r==ZERO and any(u[:3]):assert requested(u,r)==ZERO
        truth.append(dict(request=digits(u),before=digits(r),MR=digits(requested(u,r)),
            after=digits(q),outputs=digits(x[k]for k in ('EN','SINK','AUDIO','PLAY'))))
    traces={};checks=0
    for delay in product(*DELAYS):
        for name,seq in trials().items():
            t=run(seq,delay)
            last=t[-1]['asserted'].split()
            if name in ('valid','fresh_arm','missed'):assert 'PLAY'in last
            else:assert 'PLAY'not in last
            if name in ('interrupted','bounce','closed_start','missing_monitor','early_M','lost_E','short_arm'):
                assert 'SINK' not in last
            if name in ('lost_M','early_play','early_P'):assert 'AUDIO'not in last
            checks+=1
            if len(set(delay))==2:traces.setdefault(name+'_'+str(int(delay[0]))+'_'+str(int(delay[2])),t)
    return truth,dict(cases=checks,delay_corners=16,scenarios=len(trials()),traces=traces,
        netlist=dict(INV=INV,OR=OR,AND=AND))
