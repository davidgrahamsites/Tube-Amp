"""Check a single isolation-diode short and an open guard shunt.

Compare stored low-voltage supply energy independently of SCR holding
current. All diode drops and charging currents are engineering allocations.
"""
from hashlib import sha256
from itertools import product
from math import log,exp
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'evidence'
PRE=E/'guard-power.json'
RAW=515.
N=8
RB=10000.
C_NOM=220.
TOL=.02
VF=1.25
MIN_V=10.
RESERVE=.10
LDO=5.5
LOW=375.
AUX=24.92
OTHER=.00010


def hold(load,cap,diodes,drop):
    budget=MIN_V-LDO-RESERVE-diodes*drop
    time=cap*1.e-6*budget/load
    assert abs(MIN_V-load*time/(cap*1.e-6)-RESERVE-diodes*drop-LDO)<1.e-10
    return dict(cap_uF=cap,diodes=diodes,each_V=drop,available_V=budget,seconds=time)


def charge(cap,load,r,rail):
    v=rail-r*load
    if v<=MIN_V:return None
    tau=r*cap*1.e-6
    elapsed=tau*log(v/(v-MIN_V))
    assert abs(v*(1.-exp(-elapsed/tau))-MIN_V)<1.e-9
    return elapsed


def hot(n,local):
    # Use a hot high part with all remaining parts low for individual dissipation.
    lo=RB*(1.-TOL)
    hi=RB*(1.+TOL)
    each=(RAW-local)/(hi+(n-1)*lo)
    amps=(RAW-local)/(n*lo)
    return dict(count=n,local_V=local,upper_A=amps,ballast_W=(RAW-local)*amps,
        shunt_W=local*amps,peak_part_W=each**2*hi,peak_part_V=each*hi)


def block(n,failed):
    # The two input paths feed one LDO. Test one short at a time.
    # The count is a circuit connection check only.
    legs=['aux','reserve']
    faults=['intact']+[f'{name}{i}' for name in legs for i in range(n)]
    assert failed in faults
    left={name:n-int(failed.startswith(name)) for name in legs}
    return dict(short=failed,remaining=left,separation_intact=min(left.values())>0)


def main():
    ref=json.loads(PRE.read_text())
    assert ref['raw_V']==RAW and ref['eight_at_375_with_100uA']['nominal_ohm']==N*RB
    load=ref['gate']['including_housekeeping_A']+OTHER
    target=ref['source_removal_s']
    supply=[hold(load,c*.8,k,d) for c,k,d in product((68,100,C_NOM),(1,2),(.8,1.,VF))]
    worst=[k for k in supply if k['diodes']==2 and k['each_V']==VF]
    assert [z['seconds']>=target for z in worst]==[False,False,True]
    required=target*load/worst[-1]['available_V']*1.e6
    hi=N*RB*(1.+TOL)
    times=[dict(loading_A=a,raw_V=rail,cap_uF=C_NOM*1.2,seconds=charge(C_NOM*1.2,a,hi,rail))
           for a,rail in product((OTHER,.0003+OTHER,load),(LOW,RAW))]
    assert all(r['seconds'] is not None for r in times)
    shorts={n:[block(n,f) for f in ['intact']+[f'{leg}{i}' for leg in ('aux','reserve') for i in range(n)]]
            for n in (1,2)}
    assert all(row['separation_intact'] for row in shorts[2])
    assert not any(row['separation_intact'] for row in shorts[1][1:])
    stress=[dict(fault=f,**hot(n,v)) for f,n,v in [
        ('working lower clamp',8,10.),('working upper clamp',8,13.),
        ('primary clamp open at assumed 25 C ceiling',8,15.75),
        ('one ballast short',7,10.),('one ballast short upper',7,13.),
        ('reserve or shunt short',8,0.),('compound stress, one ballast and local node short',7,0.)]]
    # The backup part is specified at 8.5 mA. This is a static comparison only.
    assert max(r['upper_A'] for r in stress)<.0085
    # Deliberate negative control. No shunt, no load, no 24 V backfeed.
    def time_to(v):
        return N*RB*(1.-TOL)*C_NOM*.8e-6*log((RAW-13.)/(RAW-v))
    comparison=dict(initial_V=13.,at_25V_s=time_to(25.),at_35V_s=time_to(35.))
    out=dict(hardware_verified=False,release=False,shorts=shorts,stress=stress,
        present_from_10V_s=worst[-1]['seconds'],two_diode_effective_min_uF=required,
        target_s=target,load_A=load,hold=supply,charge=times,no_shunts=comparison,
        cap_uF=C_NOM,upper_24V_V=AUX,local_loss_V=RESERVE,additional_uA=OTHER*1e6,
        scope='Health of both sources and the reserve must be detected. A remaining diode counts only as a connection. No leakage, reverse-recovery, surge, transient shunt, temperature, monitor, thermal or safety qualification. No timing credit for automatic restart.',
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in (PRE,Path(__file__))})
    (E/'guard-faults.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    print(required,worst[-1],comparison)


if __name__=='__main__':
    main()
