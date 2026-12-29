"""Short waveform examples. The comparator and FET use explicit surrogate delays."""
from paths import V,MIN,S,POS,GND,NAMES,INPUT,CX,COMP,GATE,LIMIT,SHUNT

def fall(name,source,cp,delay,cap=LIMIT,r=SHUNT,n=2400,rail=V,scaled=False):
    dt=rail/S/n
    v=(rail+POS*source)*GND/(POS+GND)
    threshold=2.5/11.
    b=NAMES[name][1]
    fraction=3300./(b+3300.)
    if name=='mute':fraction=3300./(b+3300.+10000.)
    trip=threshold/fraction
    trigger=(rail-trip)/S
    if scaled:trigger=(rail-8.8972)/S
    high=low=0.
    off=muted=None
    speed=0.
    for i in range(1,n+1):
        t=i*dt
        supply=rail-i*dt*S
        y=supply if t<trigger+COMP else 0.
        current=min(cap,max(-cap,v/r)) if t>=trigger+COMP+delay else 0.
        previous=v
        v+=dt*((y-v)/POS-v/GND+source-current)/cp
        speed=max(speed,abs(v-previous)/dt)
        high=max(high,v-supply)
        low=min(low,v)
        if off is None and v<=.8:off=t*1e6
        if muted is None and v<=2.:muted=t*1e6
    return dict(peak_V=high,negative_V=low,end_V=v,trip_V=trip if not scaled else 8.8972,
        at_2V_us=muted,at_0p8V_us=off,peak_V_ms=speed/1000)


def steps(n=2400):
    # Separate the high-state voltage limit from the order of logic thresholds.
    d={name:fall(name,INPUT,2.5e-9,GATE,n=n) for name in NAMES}
    d['weak_sink']=fall('mode',INPUT,2.5e-9,GATE,.5e-3,n=n,scaled=True)
    d['late_gate']=fall('mode',INPUT,2.5e-9,15e-6,n=n,scaled=True)
    d['fast_mute']=fall('mute',-INPUT,2.e-9,2.e-6,2e-3,1200.,n,MIN)
    d['slow_sdz']=fall('sdz',INPUT,2.5e-9,GATE,n=n,rail=MIN)
    return d


def pair_wave(priority,stress=False,n=4800,capwire=0.,injection=300000.,adverse=False,mp=34800.,split=False,corner=False,gate=GATE,assist_fast=.8e-6,sd_extra=0.):
    # J4 shorted, J5 open, no automatic fault reset. Both channels share one rail.
    # The fourth comparator senses SDZ through 102k/43.2k. When high, it boosts
    # MUTE's sense input. Test this trade separately from the basic drive.
    rail=V if stress else MIN
    dt=rail/S/n
    ref=2.5/11.
    delta=2.e-6
    pm=mp
    ps=43200. if priority else pm
    initial=rail
    bs=POS
    bm=POS
    ims=INPUT+5e-6 if corner else INPUT
    imm=INPUT if stress else -INPUT
    k=(43200./145200.)if priority else 0.
    if adverse:
        # Opposing resistor corners. Keep all values inside the trial intervals.
        initial-=.25
        bm*=1.01
        pm*=.99
        imm-=5e-6
    rs=(ps*145200./(ps+145200.))if priority else ps
    sd=(initial+bs*ims)*rs/(bs+rs)
    mu=(initial+bm*imm)*pm/(bm+pm)
    start=mu
    sense=sd*k
    mcap=2.5e-9 if stress else 2e-9
    sc=2.5e-9
    inv=1/injection if priority else 0.
    # MUTE_CMD cable to ground and three comparator input capacitances.
    am=1/143200.
    ap=1/3300.
    drive=1/10000.
    mm=(rail/(10000.+143200.)+inv*rail)/(ap+1/(10000.+143200.)+inv)
    u=(rail*drive+mm*am)/(drive+am)
    ms=rail*3300./181300.
    rd=750. if split else SHUNT
    im=.002 if split else LIMIT
    hightrip=ref
    offtrip=ref
    if corner and stress:
        hightrip=.2048
        offtrip=.2048
        imm=55e-6
        pm*=1.01
        bm*=.99
        mu=(rail+bm*imm)*pm/(bm+pm)
        start=mu
    elif corner:
        hightrip=.2339+.006
        offtrip=.2208-.006-.010
    when={}
    peak=0.
    sd_trip=mu_trip=fourth=float('inf')
    maxsense=maxwire=maxov=maxsd=0.
    for j in range(1,n+1):
        t=j*dt
        v=rail*(1-j/n)
        current=max(0.,v-(.25 if adverse else 0.))
        aux=v if t<fourth else 0.
        input_cap=20e-12/dt
        ms=(ms*input_cap+v/178000.)/(input_cap+1/178000.+ap)
        x=drive+am+capwire/dt
        y=ap+am+input_cap+inv
        det=x*y-am**2
        g=u*capwire/dt+v*drive
        h=mm*input_cap+aux*inv
        u,mm=(y*g+am*h)/det,(am*g+x*h)/det
        if ms<=offtrip and sd_trip==float('inf'):sd_trip=t+delta+sd_extra
        if mm<=hightrip and mu_trip==float('inf'):mu_trip=t+(.3e-6 if corner and not stress else delta)
        if priority and sense<=hightrip and fourth==float('inf'):fourth=t+delta
        gs=t>=sd_trip+gate
        gm=t>=mu_trip+(gate if stress else assist_fast)
        isw=min(im,max(-im,sd/rd))if gs else 0.
        imax=im if stress else (.004 if split else .002)
        imw=min(imax,max(-imax,mu/(rd if stress else (550 if split else 1200.))))if gm else 0.
        p=sd
        old_mu=mu
        sd+=dt*((v*(t<sd_trip)-sd)/bs-sd/ps+ims-isw-((sd-sense)/POS if priority else 0.))/sc
        mu+=dt*((current*(t<mu_trip)-mu)/bm-mu/pm+imm-imw)/mcap
        if priority:sense+=dt*((p-sense)/POS-sense/43200.)/20e-12
        peak=max(peak,abs(mu-old_mu)/dt,abs(sd-p)/dt)
        maxsense=max(maxsense,sense-v)
        maxov=max(maxov,mu-v)
        maxsd=max(maxsd,sd-v)
        maxwire=max(maxwire,ms-v,mm-v)
        for key,pin in [('sdz',sd),('mute',mu)]:
            for mark,lim in [('high',2.),('low',.8)]:
                if pin<=lim:when.setdefault(key+'_'+mark+'_us',t*1e6)
    return dict(max_slew_V_ms=peak/1e3,start_mute_V=start,sdz_end_V=sd,mute_end_V=mu,
        definite_play_us=max(0.,when['sdz_high_us']-when['mute_low_us']),
        mute_guard_us=when['mute_high_us']-when['sdz_low_us'],
        mute_overrail_V=maxov,sdz_overrail_V=maxsd,
        aux_overrail_V=maxsense,commands_overrail_V=maxwire,**when)


def priority_cases(n):
    from design import INJECTION,RP,FAST
    x={}
    for high in (False,True):
        for variant,priority,dual,t,r in [('three',False,False,GATE,GND),
                ('priority_slow',True,True,GATE,43200.),('priority_fast',True,True,FAST,RP),
                ('one_lost',True,False,FAST,RP)]:
            # "one_lost" means one missing branch at SDZ and one at MUTE.
            x[variant+('_upper'if high else '_order')]=pair_wave(priority,high,n,
                150e-12 if high else 0.,INJECTION,priority and not high,r,dual,priority,t,
                2e-6 if t==GATE else .8e-6)
    x["extra_delay_order"]=pair_wave(True,False,n,0.,INJECTION,True,RP,True,True,FAST,.8e-6,2e-6)
    return x
