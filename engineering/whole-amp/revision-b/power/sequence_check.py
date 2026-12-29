"""Check nominal startup, all channel permutations of a single disturbance and final closure timing."""
from collections import Counter
from dataclasses import replace
from itertools import product
from pathlib import Path
from hashlib import sha256
import json
from consent import Bank,Gate,LastCheck,COUNT,WARMUP,QUIET,DISCONNECTED,RAIL,LOW
import restart_limits as rl
from restart import Inputs,Reserve,Primary,Contactor,COMMANDS
from copy import deepcopy

E=rl.E


def reads(t):
    return tuple(Bank(key,t,(0.,)*n) for key,n in zip('ABW',COUNT,strict=True))


def fail(frame,bank,index,level):
    group=list(frame)
    x=list(group[bank].samples)
    x[index]=level
    group[bank]=replace(group[bank],samples=tuple(x))
    return tuple(group)


def dwell():
    assert (RAIL,LOW)==(rl.HIGH_LIMIT,rl.RETURN_LIMIT)
    good,off=(True,True),True
    g=Gate()
    for t in range(DISCONNECTED):
        assert not g.check(t,reads(t),good,off)
    assert g.check(240,reads(240),good,off)
    errors=[]
    for k,qty in enumerate(COUNT):
        limit=RAIL if k<2 else LOW
        for n in range(qty):
            for e in (-limit,limit):
                assert deepcopy(g).check(241,fail(reads(241),k,n,e),good,off)
            for v in (limit+1e-6,-limit-1e-6,float('nan'),float('inf'),None):
                errors.append(('level',fail(reads(241),k,n,v)))
        base=reads(241)
        for name in 'valid dc_enabled power clock reference capture tap_check'.split():
            block=list(base)
            block[k]=replace(base[k],**{name:False})
            errors.append((name,tuple(block)))
        for tag,data in [('range',{'samples':(0.,)*(qty-1)}),('lane',{'identity':'?'}),
                         ('repeat',{'serial':240}),('skip',{'serial':242})]:
            group=list(base)
            group[k]=replace(base[k],**data)
            errors.append((tag,tuple(group)))
    errors.extend([('missing',reads(241)[:-1]),('repeat block',reads(241)+reads(241)[:1])])
    for tag,frames in errors:
        trial=deepcopy(g)
        assert not trial.check(241,frames,good,off) and not trial.vals_ok,tag
    for q,noac in [((True,False),True),((False,True),True),((True,),True),(good,False),(good,None)]:
        assert not deepcopy(g).check(241,reads(241),q,noac)
    assert not deepcopy(g).check(242,reads(242),good,off)
    for group in range(3):
        probe=deepcopy(g)
        assert not probe.check(241,fail(reads(241),group,0,50.),good,off)
        first=next(t for t in range(242,501) if probe.check(t,reads(t),good,off))
        assert first==242+WARMUP+QUIET
    return dict(first_qualified=240,channels=sum(COUNT),bad_inputs=Counter(k for k,f in errors),
                accepted_equal_limits=2*sum(COUNT),mirror_or_line=5,missed_tick=1,after_recovery_tick=first)


def sequence(fault_tick=None,slot=0,latency=0,kind='rail',lost_bias=False):
    gate=Gate()
    proof=Reserve()
    contact=Primary()
    guards=LastCheck()
    relays=[Contactor(15,12) for _ in range(2)]
    records=[]
    first=None
    running=None
    relay_time=None
    for tick in range(1570):
        ac=all(q.closed for q in relays)
        mirrors=tuple(q.mirror for q in relays)
        before=contact.state
        frame=reads(tick)
        if ac:
            # High indicated rails are expected after closure. Keep both references and W in service.
            frame=tuple(replace(b,samples=(410.,408.,374.,360.,267.,235.)) if j<2 else b
                        for j,b in enumerate(frame))
        issue=fault_tick is not None and tick==fault_tick+latency
        if issue:
            frame=fail(frame,0 if slot<6 else 1 if slot<12 else 2,slot if slot<6 else slot-6 if slot<12 else slot-12,
                       10. if slot<12 else -1.)
            if kind in ('veto','crc','missing'):
                frame=(replace(frame[0],capture=kind!='veto',valid=kind!='crc'),*frame[1:])
                if kind=='missing':frame=frame[:-1]
        good=gate.check(tick,frame,mirrors,not ac)
        was=proof.state
        state=proof.step(Inputs(tick,reset=tick==280,stage_isolated=good,run=tick==1120,
            load_released=was!='pulse',bias_ok=not(lost_bias and tick==530)),tick)
        if state!=was:records.append((tick,state))
        active=state=='playing'
        if active:
            guards.sample(before,gate.vals_ok,ac,gate.integrity_ok)
        if tick%4:continue
        contact.tick(True,active,guards.failed,mirrors,ac)
        if contact.state!=before:
            records.append((tick,contact.state))
            if contact.state=='run' and running is None:running=tick
        for j,q in enumerate(relays):
            q.step(COMMANDS.get(contact.state,(False,False))[j],False)
        if all(q.closed for q in relays) and first is None:first=tick
        if first is not None and relay_time is None and not all(q.closed for q in relays):relay_time=tick
    return dict(fault_tick=fault_tick,delayed_by=latency,slot=slot,kind=kind,
        first_closed=first,first_run=running,reopened=relay_time,veto=guards.failed,
        history=records)


def run():
    nominal=sequence()
    close=nominal['first_closed']
    assert close==1380 and nominal['first_run']==1400
    assert sequence(lost_bias=True)['first_closed'] is None
    phases=[300,520,750,960,1121,1185,1261,1325,1377,1378,1379,1380]
    tests=[sequence(t,k) for t,k in product(phases,range(20))]
    assert not any(r['first_closed'] for r in tests)
    delayed=[sequence(close-distance,0,latency,'veto')
             for distance,latency in product(range(9),range(5))]
    collisions=[r for r in delayed if r['first_closed'] is not None]
    assert len(collisions)==10 and all(r['reopened'] is not None for r in collisions)
    assert all((r['fault_tick']+r['delayed_by']>close)==(r['first_closed'] is not None) for r in delayed)
    # An actual DC return can rise after contact. An ordinary high rail, by itself, is then expected.
    running=sequence(1430,12)
    assert running['first_run']==1400 and running['reopened'] is not None
    health=[sequence(1430,0,0,k) for k in ('veto','crc','missing')]
    assert all(r['first_run'] and r['reopened'] for r in health)
    assert nominal['reopened'] is None
    return dict(scope='Synthetic clock ticks. No operating commands. Reserve levels and contact delays are event inputs, independent of the measured converter or heater response.',
        hardware_verified=False,release=False,dwell=dwell(),nominal=nominal,direct=tests,delayed=delayed,
        collisions=len(collisions),return_during_run=running,health_during_run=health,rate_Hz=4000,
        code={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),Path(__file__).with_name('consent.py'),
               Path(rl.__file__),E/'monitor-range.json',Path(rl.restart.__file__),
               rl.old.SIM.parent/'tools'/'check_reserve_start_sequence.py',rl.old.SIM.parent/'tools'/'check_primary_start_proof.py')})


if __name__=='__main__':
    doc=run()
    (E/'monitor-sequence.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    print(doc['dwell'],len(doc['direct']),doc['collisions'])
