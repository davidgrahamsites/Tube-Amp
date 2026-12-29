"""Bound RUN pickup current and test isolated steps. No transient solver or file writes."""
from pathlib import Path
from math import exp, log
import json

def read(p):
    return json.loads(p.read_text())

def audio(program):
    windows=[]
    for n in (128,256):
        d=read(program/'evidence'/f'rated-{n}.json')
        assert (d['upper_ohm'],d['lower_ohm'],d['line_V'])==(232,48890,132)
        windows.extend(d['rating']['last_four_100ms'])
    assert len(windows)==8 and all(24.9<w['power_W']<25.1 for w in windows)
    a=[w['bank_and_pass']['cb506_stage'] for w in windows]
    low=min(x['min'] for x in a)
    high=max(x['max'] for x in a)
    screen=max(w['bank_and_pass']['b_screen']['max'] for w in windows)
    return dict(count=len(a),minimum_A=low,maximum_A=high,max_screen_V=screen,
                spread_V=25.2*(high-low),edge_floor_V=.160)

def edge(tau,limit):
    # 1 us fast pole. A clean 1 V pulse sees 1 ohm on, 100 ohms down.
    v=100/101
    duration=(3+v/1000)*log(v/(v-.501))
    start=log((1-exp(-duration))/(1-exp(-duration/tau)))/(1-1/tau)
    ratio=exp(-start/tau)-exp(-start)
    return dict(lag_us=tau,level_V=limit,minimum_duration_us=duration,
                step_A=limit/ratio/22.8,step_if_25p2_A=limit/ratio/25.2,
                slope_floor_V_us=limit/(tau-1))

def calculate(here):
    program=here.parents[3]/'program'
    whole=here.parents[5]
    hot=audio(program)
    measured=read(program/'evidence/minimum.json')['groups']['strong']
    base=read(whole/'simulation/preamp-detector-regulation.json')
    preloads={x['detector']:x['resistance_ohm'] for x in base['rows']}
    taps=base['readback_ohm']
    # program/regulator.py uses the warm 36.2 k load and both active detectors.
    assert 'else v/36200' in (program/'regulator.py').read_text()
    assert taps==[1186100,1186200] and preloads['intact_strong']==96900
    assert preloads['one_upper_short']==77520
    hi=measured['weakest']['parameters']
    program_A=hi['vref']/hi['rset']+hi['iadj']
    v=measured['max_output_V']
    heater=measured['config']['heater_ohm']
    # Two original taps, three new taps. Allow all five to be low in resistance.
    tap_A=v*(sum(1/r for r in taps)+3/taps[1])/.9965
    extra=3*v/(taps[1]*.9965)
    # Do not add regulator input or the floating bias again. Bias enters B_PRE.
    basic=program_A+v/heater+v/36200+tap_A
    current=[]
    for bus in (hot['max_screen_V'],550.):
        for tag in ('intact_strong','one_upper_short'):
            for short in (False,True):
                ret=220000*.99/(1/4+1/(3 if short else 4))
                new=bus/ret+.001
                load=basic+v/preloads[tag]+new
                current.append(dict(screen_V=bus,preload=tag,shorted_return=short,
                    added_A=extra+new,hot_screen_A=hot['maximum_A']+extra+new,
                    high_A=load,high_V=load*25.2,margin_V=.64-load*25.2))
    steps=[edge(t,u) for t in (17,23) for u in (.16,.18)]
    limits=[dict(level_V=u,early_A=u/25.2,late_A=u/22.8)for u in (.64,.66)]
    headroom=[dict(bus_V=b,ideal_feed_A=(b-285.424)/646.01)for b in (295,300,307,314)]
    assert hot['spread_V']<.16 and current[0]['margin_V']>0
    assert current[-1]['margin_V']<0
    return dict(hardware_verified=False,audio=hot,program_A=program_A,heater_ohm=heater,
        output_V=v,sense_A=tap_A,incremental_sense_A=extra,loads=current,
        RUN=limits,edge=steps,headroom=headroom)

if __name__=='__main__':
    import sys
    here=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent
    print(json.dumps(calculate(here),indent=1,allow_nan=False))
