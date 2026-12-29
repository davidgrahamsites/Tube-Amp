"""Bound two separate 5 V logic islands. Do not hold up the upstream sense point."""
from hashlib import sha256
from transient import sp
from itertools import product


def run(name,cap=33.,load=20.,head=18.508106,dt=.1):
    # Steady input allowance includes 1 mA above the output load for ancillary
    # current. The two simultaneous discharge bounds intentionally double-charge
    # the isolated reservoirs. Never add their times together.
    v=load*.001
    old=head-1.-105*(v+.001)
    deck=f"""Independent reservoir bounds for one logic bank
Vraw bulk 0 PWL(0 {head} 2u {head} 2.01u 0)
Rseries bulk anode 105
Bisolate anode stored I=max(0,(v(anode,stored)-1)/.10)
Cbulk stored 0 4.7u
Ireserve stored 0 {v+.001}
Ireverse stored 0 PWL(0 0 2u 0 2.001u .050 12.001u .050 12.002u 0)
Vout v5 0 4.90
Vsupply allow 0 PWL(0 1 2u 1 2.001u 0)
Shold v5 local allow 0 isolate
.model isolate sw(Ron=.001 Roff=1T Vt=.5 Vh=.01)
Cout tank 0 {cap}u
Resr tank local .1
Ilogic local 0 {v}
.save v(local) v(stored)
.tran {dt}u 153u 0 {dt}u
.end"""
    sp.cmd('destroy all')
    sp.load(deck)
    sp.cmd('run')
    t=sp.vector('time')
    assert t[-1]>=152.999e-6
    k=next(i for i,x in enumerate(t) if x>=152e-6)
    local=sp.vector('local')[k]
    bulk=sp.vector('stored')[k]
    # 50 mA for 10 µs reserves 0.5 µC of diode reverse recovery.
    bulk_floor=old-.1*(v+.001)-((v+.001)*150+.5)/4.7
    local_floor=4.90-v*.101-v*150/cap
    assert abs(local-local_floor)<.003 and abs(bulk-bulk_floor)<.006,(bulk,bulk_floor,local,local_floor)
    return dict(name=name,dt_us=dt,n=len(t),cap_uF=cap,load_mA=load,sim_time_us=t[k]*1e6-2,
                input_V=bulk,logic_V=local,held=bulk>=5.5 and local>=4.75,
                formula_input_V=bulk_floor,formula_logic_V=local_floor,digest=sha256(deck.encode()).hexdigest())


def matrix():
    rows=[run(name,cap,current,head,dt) for (name,cap,current,head),dt in
          product([('rated',33,20,18.508106),('nominal_supply',33,20,24),
                   ('lost_cap',6.8,20,18.508106),('overload',33,95,18.508106)],(.1,.02))]
    assert all(r['held']==(r['name'] in ('rated','nominal_supply')) for r in rows)
    return dict(rows=rows,load_limit_per_bank_mA=20,power_W=(26.4-4.90)*.021,
                thermal_estimate_C=85+(26.4-4.9)*.021*66.2,
                series_peak_W=26.4**2/95,additional_pair_24V_mA=42)


def start():
    """Do not infer valid 5 V from the regulator enable pin. Both local proofs must agree."""
    fall=4.65*.98
    rise=4.65*1.02*1.025
    pull=10200*1.01
    high=(3.234/pull-10.3e-6)/(1/pull+1/99000)
    assert high>2.74 and 3.366/(10200*.99)+10e-6<.001
    assert fall-.020>4.50 and 4.90-.020>rise>4.75
    # Time is in ms. An early request is held through startup or a trip. A new
    # edge can run only after the full four-second qualification. No stored
    # permission survives an asserted asynchronous clear.
    results=[]
    for power,ct,delay,request in product((0.,60.,None),(12.,28.),(12.702857,25.496471),
                                           ('held','fresh','early_only')):
        available=1e9 if power is None else power+ct
        first=max(available,delay)+4000
        restart=max(available,5003.+delay)+4000
        ttrip=5000.+.00070
        commands=[(0,1),(4001,0),(4200,int(request!='early_only')),(4500,0),
                  (ttrip,1),(5020,1),(5100,1),(9200,1)]
        if request=='fresh':commands[-1:]=[(9190,0),(9200,1)]
        elif request=='early_only':commands[1:3]=[(4001,1),(4200,1)]
        q=prior=False
        states=[]
        for t,ck in commands:
            held=t>=available
            incoming=(delay<=t<ttrip or t>=5003.+delay)
            qualified=first<=t<ttrip or t>=restart
            if not(held and incoming):q=False
            elif ck and not prior:q=bool(qualified)
            states.append(int(q))
            prior=ck
        assert states[2]==(request!='early_only' and power is not None)
        assert not any(states[4:-1])
        assert states[-1]==(request=='fresh' and power is not None)
        results.append(states)
    return dict(cases=len(results),permitted_first=sum(s[2] for s in results),
                rearmed=sum(s[-1] for s in results),absent_supply_blocks=12,
                fall_min=fall,highest_release=rise,added_held_load_mA=.006+.344+.01+.505+.505,
                receiver_high_min=high,ready_margin_mV=(4.90-.020-rise)*1000)
