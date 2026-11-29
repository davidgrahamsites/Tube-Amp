"""Measure on-state current and off-state audio insertion of the selector shunts."""
from itertools import product
import json
import math

import numpy as np
from motion import command, contacts, optical
from control import solve
from control import TOOLS, simulate
from motion import OPTICAL
from check_buffered_selector import selector_lines, selected
from check_pedal_loop import sp


def fixture(source,r,profile,closed,short=False):
    ron,*_,coff,roff=OPTICAL[profile]
    lines=selector_lines([source,'0'],selected('clean'),short_send=short,throw_ohm=r,
                         contact_ohm=.1,fixed_channel='clean')[:-1]
    for b in ('send','normal'):
        lines += [f'Rsh_{b} {b} 0 {ron if closed else roff}',f'Csh_{b} {b} 0 {coff}']
    return lines


def response(r,profile,short):
    sp.load('\n'.join(fixture('DC 0 AC 1',r,profile,False,short)+['.end']))
    rows=[]
    try:
        for hz in (82.4,1000,20000):
            sp.cmd(f'ac lin 1 {hz} {hz}')
            gains={b:float(abs(sp.vector(f'v({b})')[0])) for b in ('send','normal')}
            rows.append(dict(hz=hz,raw_to_bus_V_per_V=gains,
                             dB_re_one_percent={k:20*math.log10(g/.01) for k,g in gains.items()}))
            sp.cmd('destroy all')
    finally:
        sp.cmd('remcirc')
    return dict(throw_ohm=r,shunt=profile,send_short=short,rows=rows)


def current(r,profile):
    # The fully shunted op amp can hit current limit. Drive the original coupling
    # capacitor with a finite ramp and reuse the contact timing of the powered transfer.
    t,w=solve(command(False,.025),.105,reset_gate=True)
    controls,edges=contacts(t,w['vk2#branch'],'mean')
    curve=optical(t,w['vled#branch'],profile)
    from audio import circuit
    lines=circuit('fault',False,r,profile,controls,curve)
    nodes=['v(out_dirty)','v(p8)','v(p9)','v(send)','v(normal)']
    t,w=simulate(lines,.105,7e-6,nodes)
    out=w['v(out_dirty)']
    currents=[(out-w[n])/r for n in ('v(p8)','v(p9)')]
    total=currents[0]+currents[1]
    assert max(abs(out))<15 and max(abs(total))<.15
    stable=(t>=edges[0]-2e-6)&(t<=edges[-1]+.0005)
    return dict(throw_ohm=r,shunt=profile,source='320 V in 10 ms on the initially selected dirty input',
                follower_current_peak_mA=1000*float(max(abs(total))),
                largest_resistor_mW=1000*r*max(float(max(it**2)) for it in currents),
                max_contact_motion_V=max(float(max(abs(w[n][stable]))) for n in ('v(send)','v(normal)')))


def main():
    ac=[response(*case) for case in product((100,470,680),OPTICAL,(False,True))]
    static=[current(*case) for case in product((100,470,680),OPTICAL)]
    result=dict(checkpoint='CB-149',temperature_C=25,send_load='10k || 2nF',normal_load='1M || 500pF',
                ac=ac,powered_fault=static)
    (TOOLS.parent/'review/selector-mute-loading.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
