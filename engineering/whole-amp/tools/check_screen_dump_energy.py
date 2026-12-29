"""Integrate the screen-dump pulse and model reservoir rebound after transformer isolation."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json
from pathlib import Path

import numpy as np

from check_screen_feed_guard import SIM, read_model
from check_screen_pass_circuit import sp

MAIN_C = 132e-6     # 220 µF cans at +20%, two in series
SCREEN_C = 55e-6    # 50 µF film, +10%
PRE_C = 120e-6      # two 50 µF sections, +20% sensitivity
EARLY_C = 60e-6
GUARD_C = 363e-9
END = 12


def simulate(legs, reverse, choke_A, opening, diode, release=None, step=2e-4, *, raw_V=500, pa=None, resistors=None):
    # The two feed configurations maximize an individual dump half (2 feeds)
    # and an individual screen feed (1 feed) in the static CB-308 corner sweep.
    feed = 1710 if legs==2 else 1890
    halves = (1666.5,1633.5) if legs==2 else (1633.5,1633.5)
    feeds=(feed,)*legs
    if resistors is not None:
        feeds,halves=resistors
        assert len(feeds)==legs and len(halves)==2 and min(*feeds,*halves)>0
    reverse_path = 'Dreturn pre ret ideal_d\nRreturn ret screen 680' if reverse else ''
    scr = '1' if release is None else f'PWL(0 1 {release} 1 {release+1e-6} 0)'
    net=f"""Post-trip stored-energy sensitivity
.options method=gear reltol=1e-5 vntol=1e-7
Vin incoming 0 {raw_V}
Vcmd enable 0 PWL(0 1 {opening} 1 {opening+.000005} 0)
Sfeed incoming ac enable 0 power_contact
.model power_contact SW(Ron=.1 Roff=1T Vt=.5 Vh=.1)
Din ac main ideal_d
.model ideal_d D(Is=1n N=.1 Rs=.02)
Cbank main 0 {MAIN_C} IC={raw_V}
Rbalance main 0 440k
Rch main coil 75
Lch coil screen 8 IC={choke_A}
Cscreen screen 0 {SCREEN_C} IC={raw_V}
Dcatch screen main DI_US1M
Cpre pre 0 {PRE_C} IC=267.11
Rearly pre early 10k
Cearly early 0 {EARLY_C} IC=237.11
Rupper pre href 39k
Rlower href 0 39k
Cupper pre href 100n IC=133.555
Clower href 0 100n IC=133.555
{reverse_path}
Cguard monitor 0 {GUARD_C} IC=425.78
Rmonitor monitor 0 4.0249meg
Rhalf1 monitor mid {halves[0]}
Rhalf2 mid anode {halves[1]}
Vdump anode current 0
Sscr current 0 gate 0 thyristor
.model thyristor SW(Ron=.1 Roff=1T Vt=.5 Vh=.1)
Vgate gate 0 {scr}
{diode}
"""
    for i,value in enumerate(feeds):
        net+=f'Rfeed{i} screen pin{i} {value}\nDsteer{i} pin{i} monitor DI_US1M\n'
    if pa:
        net+=pa['branch']
    sp.load(net+'.end')
    keys=('v(main)','v(screen)','v(pre)','v(early)','v(href)','v(monitor)','v(pin0)','i(lch)','i(vdump)','i(vin)')
    pins=tuple(f'v(pin{i})' for i in range(1,legs)) if resistors is not None else ()
    sp.cmd('save '+' '.join(keys+pins+(('v(pabank)','i(vback)') if pa else ())))
    sp.cmd(f'tran {step} {END} 0 {step} uic')
    t=np.array(sp.vector('time'))
    assert t[-1]>=END-1e-7
    main,raw,pre,early,href,mon,pin,coil,amps,source=(np.array(sp.vector(k)) for k in keys)
    screen_pins=[pin]+[np.array(sp.vector(k)) for k in pins] if resistors is not None else [pin]*legs
    if pa:
        bank,back=(np.array(sp.vector(k)) for k in ('v(pabank)','i(vback)'))
    sp.cmd('destroy all')
    post=np.flatnonzero((t>opening)&(amps<.005))
    assert len(post)
    when=float(t[post[0]])
    powers=[(raw-v)**2/r for v,r in zip(screen_pins,feeds)]
    half_power=amps**2*max(halves)
    def integrate(v): return float(np.trapezoid(v,t))
    dissipated=integrate(sum(powers)+amps**2*sum(halves))
    # Include both reference capacitors and the screen choke in the balance.
    def stored(x,y,z,w,h,m,i):
        return .5*(MAIN_C*x*x+SCREEN_C*y*y+PRE_C*z*z+EARLY_C*w*w+
                   100e-9*((z-h)**2+h*h)+GUARD_C*m*m+8*i*i)
    initial=stored(raw_V,raw_V,267.11,237.11,133.555,425.78,choke_A)
    final=stored(main[-1],raw[-1],pre[-1],early[-1],href[-1],mon[-1],coil[-1])
    extra={}
    if pa:
        initial+=.5*pa['cap_F']*pa['initial_V']**2
        final+=.5*pa['cap_F']*bank[-1]**2
        energy=.5*pa['cap_F']*(pa['initial_V']**2-bank[-1]**2)
        drawn=integrate(bank*back)
        assert abs(energy-drawn)<.003
        extra=dict(pa_end_V=float(bank[-1]),pa_peak_back_A=float(back.max()),pa_drawn_J=drawn,
                   pa_into_main_J=integrate(main*back),pa_path_loss_J=integrate((bank-main)*back))
    incoming=integrate(-raw_V*source)
    other=initial+incoming-final-dissipated
    assert other>-.005 and incoming>-.005
    arm=None if release is None else t>=release+5e-5
    return dict(step_s=step,release_s=release,falls_below_5mA_s=when,
                feed_peak_W=max(float(p.max()) for p in powers),feed_J_each=max(map(integrate,powers)),
                dump_peak_W_hot_half=float(half_power.max()),dump_J_hot_half=integrate(half_power),
                dump_J_total=integrate(amps**2*sum(halves)),scr_peak_A=float(amps.max()),
                max_raw_V=float(raw.max()),max_raw_after_isolation_V=float(raw[t>=opening+5e-6].max()),
                after_release_peak_pin_V=None if arm is None else float(pin[arm].max()),
                after_release_peak_raw_V=None if arm is None else float(raw[arm].max()),
                end_main_V=float(main[-1]),end_pre_V=float(pre[-1]),initial_stored_J=initial,
                source_J=incoming,final_stored_J=final,feed_plus_dump_J=dissipated,other_losses_J=other,**extra)


def test(job, diode):
    legs,reverse,choke,opening=job
    args=(legs,reverse,choke,opening,diode)
    held=simulate(*args)
    release=simulate(*args,release=held['falls_below_5mA_s'])
    return dict(feeds=legs,reverse_path=reverse,initial_choke_A=choke,opening_s=opening,
                held=held,released=release)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('us1m_model',type=Path)
    model=read_model(p.parse_args().us1m_model)
    jobs=list(product((1,2),(False,True),(0,.288),(.026,.040)))
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(partial(test,diode=model),jobs))
    # Refine the two cases with the largest pulse energy in either resistor.
    corners={max(range(len(rows)),key=lambda i:rows[i]['held'][k]) for k in ('dump_J_hot_half','feed_J_each')}
    refined=[dict(index=i,held=simulate(*jobs[i],model,step=5e-5)) for i in sorted(corners)]
    (SIM/'screen-dump-energy.json').write_text(json.dumps(dict(checkpoint='CB-309',hardware_verified=False,
        source_limit_V=500,analysis_s=END,scope='Main, screen, preamp, heater-reference and guard reservoirs. Pass device shorted. Audio, PA-bank return and re-energization excluded.',
        rows=rows,refinements=refined),indent=2,allow_nan=False)+'\n')
