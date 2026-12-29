"""Replay the six-node interlock, signed error, pickup faults and startup sequencing."""
from dataclasses import replace
from itertools import product
from pathlib import Path
import json
import math
import numpy as np

import models as m
from interlock import PORTS, RATE, Frame, Isolation, LIMIT
import check_residual_monitor as old
from check_primary_start_proof import COMMANDS, Contactor, Interlock as Primary
from check_reserve_start_sequence import Inputs, Interlock as Reserve


def pickups():
    corners = list(old.corners())
    ends = {}
    for nominal in (-LIMIT, LIMIT):
        y = [float(old.rail_from_indication(nominal,c)) for c in corners]
        ends[nominal]=[min(y), max(y)]
    assert max(abs(x) for pair in ends.values() for x in pair) < 5.
    adc = [old.adc_for_rail(v,c) for v,c in product((-550.,550.),corners)]
    assert max(map(abs,adc))<1.2
    attempts=blocked=0
    concealed=[]
    for index,polarity in product(range(6),(-1,1)):
        real = np.zeros(6)
        real[index] = polarity*5.
        vals=[old.REF+old.K*old.adc_for_rail(real[index],c) for c in corners]
        closest=min(vals,key=abs)
        assert abs(closest)>LIMIT
        real[index]=closest
        for lane in range(2):
            for sensor in range(6):
                for defect in ('pickup open','low arm short','buffer at zero rail code','high element short','low arm open','lane frozen at cold'):
                    if defect.startswith('lane') and sensor:
                        continue
                    y=old.apply_fault(real,sensor,defect)
                    readings=[Frame(1,tuple(real)),Frame(1,tuple(real))]
                    readings[lane]=Frame(1,tuple(y))
                    attempts+=1
                    blocked+=int(not all(f.low() for f in readings))
        both=Frame(1,tuple(old.apply_fault(real,index,'pickup open')))
        if both.low():
            concealed.append([PORTS[index],polarity])
    assert attempts==blocked==744 and len(concealed)==12
    return dict(channels=PORTS, signed_corners=len(corners), true_endpoints_V=ends,
                differential_V_at_550=[min(adc),max(adc)], tested=attempts, blocked=blocked,
                shared_open_false_quiet=concealed)


def budget():
    basis=json.loads((m.SIM/'residual-monitor.json').read_text())['power']
    parts={'three ADS131M06 at 6.6 mA':3*6.6,'five bias buffers':5*1.5,
           'twelve rail buffers':12*.028,'other circuits, allocation':5.}
    watts=sum(parts.values())*.0033
    vin=basis['raw_min_V']
    amps=watts/(.75*vin)+.0004
    assert amps<.010
    return dict(mA_at_3V3=parts,raw_min_V=vin,estimated_W=watts,efficiency=.75,estimated_input_A=amps,
                margin_A=.010-amps, minimum_efficiency=watts/(.0096*vin),
                bias_channels=['startup','grid','hold_cap','proof_shunt','native_bias','spare'],
                rail_banks={'A':PORTS,'B':PORTS})


def exercise(mode, index=0):
    isolation, reserve, primary = Isolation(), Reserve(), Primary()
    contacts=[Contactor(15,12),Contactor(15,12)]
    ac=False
    halted=False
    pending=False
    events=[]
    first_pulse=first_closed=first_ready=None
    mirrors=(True, True)
    for tick in range(2100):
        volts=[0.]*6
        upset = mode in ('high','negative') or (mode==reserve.state and reserve.state in
                 ('charging','pulse','recovery','ready')) or (
                 mode=='brief' and primary.state=='test_k2' and tick%4==1) or (
                 mode=='late' and primary.state=='pick_k1') or (
                 mode=='closing' and primary.state=='pick_pair' and not ac)
        if upset:
            volts[index]=-8. if mode=='negative' else 8.
        a=b=Frame(tick,tuple(volts))
        if mode in ('power','crc','reference','return_path','capture_clear') and tick==540:
            b=replace(b,**{mode:False})
        if mode=='stale' and tick==540:
            a=replace(a,serial=tick-1)
        if mode=='nan':
            a=replace(a,volts=tuple([float('nan')]+volts[1:]))
        if mode=='lost channel':
            b=replace(b,volts=tuple(volts[:-1]))
        if mode=='mirror fault':
            mirrors=(True,False)
        if mode=='unexpected AC' and primary.state=='test_k2':
            ac=True
        good=isolation.sample(tick,a,b,mirrors,not ac)
        if good and first_ready is None:
            first_ready=tick
        was=reserve.state
        state=reserve.step(Inputs(tick, reset=tick==280, stage_isolated=good, run=tick==1120,
            pulse_valid=mode!='no reserve',load_released=was!='pulse',bias_ok=mode!='bias loss' or tick!=530),tick)
        if state=='pulse' and first_pulse is None:
            first_pulse=tick
        if state!=was:
            events.append((tick,state))
        # A 250 us veto must survive the slower 1 ms contact logic.
        observing=primary.state in ('ready','test_k2','release_k2','pick_k1')
        closing=primary.state=='pick_pair' and not ac
        if state=='playing' and (observing or closing) and (ac or not isolation.valid_low_now):
            pending=True
        if tick%4:
            continue
        before=primary.state
        request=state=='playing' and not halted
        primary.tick(True,request,pending or (observing and (ac or not isolation.valid_low_now)),mirrors,ac)
        if request and before!='off' and primary.state=='off':
            halted=True
        if before!=primary.state:
            events.append((tick,primary.state))
        for i,c in enumerate(contacts):
            c.step(COMMANDS.get(primary.state,(False,False))[i],mode==f'weld {i+1}')
        mirrors=tuple(c.mirror for c in contacts)
        ac=all(c.closed for c in contacts)
        if ac and first_closed is None:
            first_closed=tick
    return dict(scenario=mode,port=PORTS[index],first_qualified_tick=first_ready,
                first_proof_tick=first_pulse,first_pair_tick=first_closed,transitions=events,
                final_contact_sequence=primary.state)


def main():
    runs=[exercise(s) for s in ('healthy','power','crc','reference','return_path','capture_clear',
          'stale','nan','lost channel','mirror fault','unexpected AC','no reserve','bias loss','weld 1','weld 2')]
    runs.extend(exercise(s,i) for s,i in product(('high','negative','charging','pulse','recovery','ready','brief','late','closing'),range(6)))
    assert runs[0]['first_qualified_tick']==240 and runs[0]['first_pair_tick'] is not None, runs[0]
    assert not any(r['first_pair_tick'] is not None for r in runs[1:]),[r for r in runs[1:] if r['first_pair_tick'] is not None]
    assert all(r['first_proof_tick'] is None for r in runs if r['scenario'] in ('high','negative','weld 1','weld 2'))
    result=dict(scope='Logic fixture only. Six low indications on each bank, 50 ms at 4 kHz. Require both mirrors and primary AC absent for 60 ms. The release test precedes main power. No live control.',
                pickup=pickups(),supply=budget(),sequence=runs,rate_Hz=RATE,hardware_verified=False,
                inputs_sha256={p.name:m.sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),Path(__file__).with_name('interlock.py'),Path(old.__file__),m.SIM/'residual-monitor.json')},
                exclusions='Independent front ends and veto capture assumed. A common broken tap can fool both. Weld and sensor inputs are simulated. This does not establish safe touch or physical isolation.')
    (m.OUT/'restart.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(len(runs),runs[0],result['supply'])


if __name__=='__main__':
    main()
