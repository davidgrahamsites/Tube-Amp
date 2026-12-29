"""Time the electrical removal of drive from JM905 under single faults and control-rail loss."""
from itertools import product
import json
from math import expm1
import numpy as np

import spice_runtime as sp
from check_return_contact_drive import (
    BUS_BLEED, CONDITIONS, GATE_FEED, GATE_UP, HOT_NFET, HOT_PFET,
    LED_R, PART_ERROR, SHUNT_R, SIM)

EVENT = .000200
CONTROL_DELAY = .000100
CABLE = 5e-9            # per conductor to control return, plus the same across each pair
GATE_CAP = 4e-9         # effective N-channel gate capacitance sensitivity
END = .005


def build(rail, logic, vf, bus_cap, fault):
    off = EVENT+CONTROL_DELAY
    common_stuck = fault in ('feed_short','feed_and_receiver_short')
    input_hiz = fault in ('control_unpowered','unpowered_and_receiver_short')
    static_high = fault=='all_phase_commands_held'
    stuck = fault in ('receiver_short','unpowered_and_receiver_short','feed_and_receiver_short')
    # All commands start active. An unpowered output disconnects and leaves the
    # actual local pull-down to remove gate charge. The LED supply remains live.
    fall = f'PWL(0 {logic} {off} {logic} {off+1e-7} 0)'
    isolate = f'PWL(0 1 {EVENT} 1 {EVENT+1e-7} 0)' if input_hiz else '1'
    source = str(logic) if input_hiz else fall
    deck = [f'''JM905 independent LED cutoff with stored charge
Vrail ps 0 {rail}
Vdrive drive 0 {source}
Vlive live 0 {isolate}
Vheld held 0 {logic}
.model conn sw(ron=25 roff=1e12 vt=.5 vh=.03)
.model body D(Is=1n N=1.8 Rs=1)
.model reverse_clamp D(Is=2n N=1.8 Rs=1)
Rpu ps pg {GATE_UP*(1+PART_ERROR)}
Rpd pg pd {GATE_FEED*(1-PART_ERROR)}
Cpg ps pg 1n
Bgate pd 0 I=V(pd)*min(1,max(0,(V(enable)-.30)/.20))/{HOT_NFET}+50u*tanh(V(pd))
Dgate 0 pd body
Scommon drive es live 0 conn
Rcommon es enable 100
Rge enable 0 {4700*(1+PART_ERROR)}
Cge enable 0 {GATE_CAP}
Bfeed ps bus I=V(ps,bus)*min(1,max(0,(V(ps,pg)-.30)/.20))/{HOT_PFET}+100u*tanh(V(ps,bus))
Dfeed bus ps body
Rfeed_bleed bus 0 {BUS_BLEED*(1+PART_ERROR)}
Cfeed bus 0 {bus_cap}
''']
    if common_stuck:
        deck.append('Rfeed_short ps bus .05')
    # Size Is for the selected forward voltage at 5 mA. This is an electrical
    # diode sensitivity at 27 C, not a model of optical storage or contact motion.
    scale = 1.8*8.617333262e-5*300.15
    saturation = .005/expm1((vf-.005*2)/scale)
    deck.append(f'.model led D(Is={saturation} N=1.8 Rs=2)')
    for n in range(3):
        gate_source = 'held' if static_high else 'drive'
        deck.append(f'''Sphase{n} {gate_source} gx{n} live 0 conn
Rg{n} gx{n} g{n} 100
Roff{n} g{n} 0 {4700*(1+PART_ERROR)}
Cg{n} g{n} 0 {GATE_CAP}
Rballast{n} bus ao{n} {LED_R*(1-PART_ERROR)}
Rwa{n} ao{n} a{n} 1
Rwk{n} k{n} d{n} 1
Bphase{n} d{n} 0 I=V(d{n})*min(1,max(0,(V(g{n})-.30)/.20))/{HOT_NFET}+50u*tanh(V(d{n}))
Dbody{n} 0 d{n} body
Dled{n} a{n} measure{n} led
Vled{n} measure{n} k{n} 0
Dreverse{n} k{n} a{n} reverse_clamp
Rsh{n} a{n} k{n} {SHUNT_R*(1+PART_ERROR)}
Ca{n} a{n} 0 {CABLE}
Ck{n} k{n} 0 {CABLE}
Cak{n} a{n} k{n} {CABLE}''')
    if stuck:
        deck.append('Rreceiver_short d2 0 .05')
    deck.extend(['.options temp=27 tnom=27 itl4=300','.end'])
    return '\n'.join(deck)


def last_above(t, current, threshold):
    active = np.flatnonzero(current>=threshold)
    if not len(active):
        return 0.
    end = active[-1]+1
    if end==len(t):
        return None
    return float(max(0,t[end]-EVENT))


def simulate(settings,step=.25e-6):
    rail,logic,vf,bus_cap,fault=settings
    sp.load(build(*settings))
    currents=[f'i(vled{n})' for n in range(3)]
    sp.cmd('save '+' '.join(currents+['v(bus)']+[f'v({node}{n})' for n in range(3) for node in ('a','k')]))
    sp.cmd(f'tran {step} {END} 0 {step}')
    t=np.array(sp.vector('time'))
    if len(t)<2 or t[-1]<END-1e-9:
        raise ValueError(f'Incomplete drive transient at {t[-1] if len(t) else 0}. {sp.logs[-5:]}')
    amps=[np.array(sp.vector(k)) for k in currents]
    differential=[np.array(sp.vector(f'v(a{n})'))-np.array(sp.vector(f'v(k{n})')) for n in range(3)]
    bus=np.array(sp.vector('v(bus)'))
    sp.cmd('destroy all')
    assert all(np.isfinite(w).all() for w in [*amps,*differential,bus])
    return dict(rail_V=rail,logic_V=logic,led_forward_at_5mA_V=vf,bus_C_F=bus_cap,fault=fault,step_s=step,
                initial_LED_A=[float(w[0]) for w in amps],end_LED_A=[float(w[-1]) for w in amps],
                below_400uA_s=[last_above(t,w,.000400) for w in amps],
                below_50uA_s=[last_above(t,w,.000050) for w in amps],
                peak_LED_A=max(float(w.max()) for w in amps),
                peak_LED_reverse_V=max(max(0.,float(-w.min())) for w in differential),
                final_bus_V=float(bus[-1]))


def main():
    faults=('healthy','feed_short','receiver_short','all_phase_commands_held',
            'control_unpowered','unpowered_and_receiver_short','feed_and_receiver_short')
    settings=list(product(CONDITIONS['reed_feed_V'],(3.3,5.25),(.9,1.7),(1e-9,100e-9),faults))
    extras=[(max(CONDITIONS['reed_feed_V']),5.25,.9,c,'all_phase_commands_held') for c in (1e-6,4.7e-6)]
    rows=[simulate(x) for x in settings+extras]
    normal=[r for r in rows[:len(settings)] if r['fault']!='feed_and_receiver_short']
    assert all(all(t is not None for t in r['below_50uA_s']) for r in normal)
    assert all(r['below_400uA_s'][2] is None for r in rows[:len(settings)] if r['fault']=='feed_and_receiver_short')
    worst=max(normal,key=lambda r:max(r['below_50uA_s']))
    repeated=simulate((worst['rail_V'],worst['logic_V'],worst['led_forward_at_5mA_V'],worst['bus_C_F'],worst['fault']),.05e-6)
    assert abs(max(worst['below_50uA_s'])-max(repeated['below_50uA_s']))<1e-6
    record=dict(checkpoint='CB-323',hardware_verified=False,event_s=EVENT,
                assumed_request_to_active_gate_s=CONTROL_DELAY,normal_bus_cap_ceiling_F=100e-9,
                cable_cap_each_F=CABLE,n_gate_C_F=GATE_CAP,p_gate_C_F=1e-9,
                rows=rows,refined_worst=repeated)
    (SIM/'return-driver-release.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
