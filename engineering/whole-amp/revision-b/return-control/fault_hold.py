"""Powered-fault extension. Preserve the ordinary reset chain, including its missed-trip limit."""
from itertools import product
from math import log
from interlock import gates,ZERO,digits

# HCS14 has six inverters. BIND is held low. Extra OR and AND use standard 14-pin order.
INV=(('R0','NR'),('S','NS'),('INHIBIT','ALLOW'),('S','SX'),('SX','SDCMD'),('BIND','NC'))
OR=(('RUN_BAD','FAULT_BAD','STOP'),('NR','FAULT_BAD','EXTEND'),
    ('EN_F','HOLD','SREQ'),('RUN_BAD','DONE','INHIBIT'))
AND=(('OFF','NS','START'),('EXTEND','S','HOLD'),('SREQ','ALLOW','MR_S'),('S','NR','MR_T1'))
OPTIONS={'one':(1,1000.),'two':(2,1000.),'three':(3,300.)}

def timing(n,c,leak=20.,residual=.05,tol=.60):
    # Apply the timing allowance to the charge bound. CT in nF, current in nA.
    fastest=c*tol*(1.23-residual)*.60/(220+leak)
    slowest=c*1.2*1.23*1.40/(220-leak)
    stop=1.405 # Explicit 5 ms margin from detection to MUTE at U2.
    return dict(stages=n,nominal_nF=c,nominal_s=n*(c/175+.0005),
        lower_s=n*fastest,upper_s=n*slowest,minimum_nF_per_stage=stop*(220+leak)/(.60*(1.23-residual)*n),
        leakage_limit_nA=c*tol*(1.23-residual)*.60*n/stop-220,
        residual_limit_V=1.23-stop*(220+leak)/(.60*n*c*tol),
        one_CT_open_s=.012+(n-1)*fastest,one_stage_skipped_s=(n-1)*fastest,
        one_parallel_open_s=n*fastest-fastest/3 if c==300 else None,
        early_sensitivity_s=n*c*tol*(1.23-residual)*.60/(220+100),
        cap_40percent_s=n*c*.4*(1.23-residual)*.60/(220+leak),
        capture_min_us=99000*9e-9*log((3.12-.4)/(.36*3.4+.101))*1e6,
        delayed_low_max_V=.4+.101,delayed_high_min_V=3.12-.4-.101)

def pins(u,r,s,done,enf):
    e,m,p,run,fault=u
    y=gates((e,m,p,run and not fault),r)
    y.update(S=s,DONE=done,EN_F=enf,RUN_BAD=not run,FAULT_BAD=fault,BIND=False)
    def execute(a):
        if len(a)==2:y[a[1]]=not y[a[0]]
        else:y[a[2]]=(y[a[0]] or y[a[1]])if a in OR else (y[a[0]] and y[a[1]])
    for a in (INV[0],INV[1],INV[3],INV[4],INV[5],OR[0],OR[1],OR[3],INV[2],
             AND[0],AND[1],OR[2],AND[2],AND[3]):execute(a)
    assert y['OK']==(not y['STOP'])
    y['MR0']=y['OK'] and (y['R0']or y['START'])
    return y

def truth():
    count=0
    for flags in product((False,True),repeat=12):
        u,r=flags[:5],flags[5:9]
        s,done,enf=flags[9:]
        e,m,p,run,fault=u
        y=pins(u,r,s,done,enf)
        assert y['MR0']==(run and not fault and(r[0] or not any((s,e,m,p))))
        assert y['MR_S']==(run and not done and(enf or(s and(fault or not r[0]))))
        assert y['MR_T1']==(s and not r[0])
        assert y['SDCMD']==s
        if not run:assert not y['MR_S'] and not y['MR0'] and not y['SINK']
        if fault:assert not y['SINK']and not y['PLAY']
        count+=1
    return count

def sequence(n,c,run_fault=False,brief=False,normal=False,open_cap=False):
    # Independent event reachability from settled play. All times are relative to FAULTZ low.
    # Use early timer limits, 5 ms for mute and a late EN_F release. No contact may rearm.
    active=(True,)*4
    healthy=(True,True,True,True,False)
    broken=(True,True,True,not run_fault,not normal)
    if normal:broken=(False,True,True,True,False)
    states=[]
    def save(t,u,r,s,done,enf):
        y=pins(u,r,s,done,enf)
        states.append(dict(ms=t,command=digits(u),R=digits(r),S=s,done=done,
            delayed_en=enf,MR_S=y['MR_S'],MR_T1=y['MR_T1'],MR0=y['MR0'],
            asserted=' '.join(k for k in ('SDCMD','SINK','AUDIO','PLAY')if y[k])))
        return y
    save(-10.,healthy,active,True,False,True)
    first=save(0.,broken,active,True,False,True)
    ready=(True,False,False,False)if normal else ZERO
    if not normal:assert not first['MR0']
    s=first['MR_S']
    after=save(.10,broken,ready,s,False,True)
    last=healthy if brief else broken
    late=save(5.,last,ready,s,False,False)
    if run_fault or normal:
        assert not late['MR_S']
        save(5.1,last,ready,False,False,False)
    else:
        assert s and late['MR_S'] and late['MR_T1'] and not late['MR0']
        timer=timing(n,c)
        at=.1+1000*timer['one_CT_open_s' if open_cap else 'lower_s']
        stop=save(at,last,ZERO,True,True,False)
        assert not stop['MR_S']
        reset=save(at+.1,last,ZERO,False,False,False)
        assert not reset['MR0'] and not reset['MR_S']
    return states

def result():
    out={}
    for name,(n,c)in OPTIONS.items():
        out[name]=dict(window=timing(n,c),scenarios={
            k:sequence(n,c,**kwargs)for k,kwargs in (
            ('powered',{}),('cleared_early',{'brief':True}),('supply_lost',{'run_fault':True}),
            ('normal_off',{'normal':True}),('open_timer',{'open_cap':True}))})
    return dict(combinations=truth(),INV=INV,OR=OR,AND=AND,variants=out)
