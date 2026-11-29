"""Compare direct relay base inhibition against false commands and stored charge."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from subprocess import TimeoutExpired
from pathlib import Path
from tempfile import TemporaryDirectory

from held_driver_feed import MODULE, REFERENCE, measures, switch


def branch(name, cap, force, clamp, short):
    c = '1p' if cap == 0 else f'{cap}u'
    return f"""
Rfeed{name} first in{name} 390
Cin{name} in{name} 0 100n Rser=.1
Breg{name} in{name} adj{name} I=limit(V(in{name},adj{name})/110,0,.0114)
Dled{name} adj{name} m{name} optical
Vled{name} m{name} col{name} 0
Rshunt{name} adj{name} col{name} 6.8k
Qcmd{name} col{name} base{name} 0 2N3904
Bleak{name} col{name} 0 I=30u*limit(V(col{name}),0,1)
Rcmd{name} {force} base{name} 2.2k
Rbe{name} base{name} 0 47k
Cbe{name} base{name} 0 {c} Rser=.1
Dfast{name} base{name} discharge{name} schottky
Rfast{name} discharge{name} {force} 150
Sclamp{name} base{name} 0 {clamp} 0 sink
Rfault{name} col{name} 0 {'.1' if short else '1T'}
Dpower{name} in{name} supply steering
"""


def simulate(job, transform=None, extra_tests=None, feed_stage=None, measure_runner=measures, bypass_command='0'):
    library, raw_v, temp, cap, stimulus, fault = job
    raw = str(raw_v)
    held = 'PWL(0 4.6 2m 4.6 2.01m 0 7m 0)'
    command = '0'
    clear = '0'
    isolate = '1'
    delay = '0'
    if stimulus == 'on before loss':
        command = '5.25'
    elif stimulus == 'command off':
        held = '4.6'
        command = 'PWL(0 5.25 2m 5.25 2.001m 0)'
    elif stimulus in ('clear on', 'clear late'):
        held = '4.6'
        clear = 'PWL(0 0 2m 0 2.001m 1)'
        command = '5.25' if stimulus == 'clear on' else 'PWL(0 0 5m 0 5.001m 5.25)'
    elif stimulus == 'restart in reset':
        held = 'PWL(0 0 1m 4.6)'
        clear = '1'
        command = '5.25'
    elif stimulus == 'source isolated':
        isolate = 'PWL(0 1 2m 1 2.001m 0)'
        command = 'PWL(0 0 2.01m 0 2.011m 5.25)'
    elif stimulus.startswith('delay '):
        end = 2 + int(stimulus.split()[1])/1000
        delay = f'PWL(0 1 {end:g}m 1 {end+.0001:g}m 0)'
        command = 'PWL(0 0 2m 0 2.001m 5.25)'
    elif stimulus.startswith('partial '):
        floor=float(stimulus.split()[1])
        held=f'PWL(0 4.6 2m 4.6 2.01m {floor})'
        command='PWL(0 0 2m 0 2.001m 5.25)'
    elif stimulus == 'release after false':
        held='PWL(0 0 1m 4.6)'
        clear='PWL(0 1 2m 1 2.001m 0)'
        command='PWL(0 5.25 1.5m 5.25 1.501m 0)'
    elif stimulus == 'fresh command':
        held='PWL(0 0 1m 4.6)'
        clear='PWL(0 1 2m 1 2.001m 0)'
        command='PWL(0 0 3m 0 3.001m 5.25)'
    elif stimulus == 'both cold':
        raw=f'PWL(0 0 1m {raw_v})'
        held='PWL(0 0 .8m 4.6)'
        clear='1'
        command='5.25'
    elif stimulus == 'second supply gone':
        raw = f'PWL(0 {raw_v} 2m {raw_v} 2.01m 0)'
        command = 'PWL(0 0 2.01m 0 2.011m 5.25)'
    elif stimulus == 'startup':
        raw = f'PWL(0 0 1m {raw_v})'
        held = '0'
        command = '5.25'
    else:
        start = 2 + float(stimulus)
        command = f'PWL(0 0 {start:g}m 0 {start+.001:g}m 5.25)'
    gate = '0' if fault == 'clamp open' else 'gate'
    deck = f"""Direct clamp on grounded relay command transistors
.lib "{REFERENCE}"
.lib "{library}"
.lib "{Path.home()/'Library/Application Support/LTspice/lib/cmp/standard.bjt'}"
Vsource src 0 {raw}
Visolate isolate 0 {isolate}
.model isolator SW(Ron=.01 Roff=1T Vt=.5)
Ssource src raw isolate 0 isolator
Rsource raw 0 100Meg
V12 twelve 0 12
Vheld held 0 {held}
Vcmd command 0 {command}
.model pfet SW(Ron=20 Roff=1e11 Vt=1.6 Vh=.05)
.model clamp D(Bv=15 Ibv=5m Cjo=100p)
.model body D(Is=2p)
.model optical D(Is=1e-15 N=3.5 Rs=8)
.model schottky D(Is=100n N=1.1 Rs=3 Cjo=10p)
.model steering D(Is=2p Rs=2 Cjo=5p)
.model sink SW(Ron=10 Roff=1e10 Vt=3.5 Vh=.05)
.model gatez D(Bv=8.2 Ibv=5m Rs=8 Cjo=150p)
Dpowerraw raw supply steering
Cpower supply 0 100n Rser=.2
Bidle supply 0 I=11u*limit(V(supply),0,1)
Rpull supply gate 10k
Rgate gate 0 1Meg
Dzlimit 0 gate gatez
Cgate gate 0 100p
Vclearctl clearctl 0 {clear}
Vdelay latehold 0 {delay}
Sdelay gate 0 latehold 0 isolator
.model clear_sink SW(Ron=100 Roff=1T Vt=.5)
Sclr clear 0 clearctl 0 clear_sink
Rclear held clear 5.1k
Cclear clear 0 100p
Rdivtop clear sense 90.9k
Rdivbot sense 0 10k
Cdiv sense 0 15p
Xdetect 0 0 sense unused gate supply TPS3701_TRANS
Runused unused 0 1Meg
"""
    deck += switch('a','raw','first','twelve','33.2k','10k','4.7k','10k',None)
    if feed_stage is not None:
        deck += feed_stage
    deck += 'Rwtop first witness 100k\nRwbottom witness 0 10k\n'
    for name, cmd, inhibit, short in (('main','command',gate,fault=='collector short'),
                                      ('bypass',bypass_command,'gate',False)):
        driver = branch(name,cap,cmd,inhibit,short)
        if transform is not None:
            driver = transform(driver,name)
        deck += driver
    deck += f'.temp {temp}\n.options method=gear plotwinsize=0\n.tran 0 6.4m 0 .5u\n'
    tests = dict(before='AVG I(Vledmain) FROM=1.5m TO=1.9m',
                 after='MAX I(Vledmain) FROM=2.02m TO=6.2m',
                 whole_fault='MAX I(Vledmain) FROM=2m TO=6.2m',
                 charge='INTEG I(Vledmain) FROM=2m TO=6.2m',
                 off='MAX I(Vledmain) FROM=5.6m TO=6.2m',
                 other='MAX I(Vledbypass) FROM=1.5m TO=6.2m',
                 gate_v='AVG V(gate) FROM=5.6m TO=6.2m',
                 final_base='MAX V(basemain) FROM=5.6m TO=6.2m',
                 power_v='MIN V(supply) FROM=5.6m TO=6.2m')
    if stimulus in ('startup','restart in reset','both cold'):
        tests['starting_led']='MAX I(Vledmain) FROM=0 TO=1.9m'
        tests['starting_charge']='INTEG I(Vledmain) FROM=0 TO=1.9m'
    if extra_tests:
        tests.update(extra_tests)
    if stimulus in ('on before loss','command off','clear on') and fault is None:
        tests['last_led']='WHEN I(Vledmain)=10u FALL=LAST TD=2m'
    if stimulus == 'on before loss' and fault is None:
        tests['detected']='WHEN V(gate)=3.55 RISE=1 TD=2m'
    for name,expr in tests.items():
        deck+=f'.meas tran {name} {expr}\n'
    case = dict(raw_V=raw_v,temperature_C=temp,base_uF=cap,stimulus=stimulus,fault=fault)
    try:
        case.update(measure_runner(deck,tests))
    except (TimeoutExpired, RuntimeError, ValueError, AssertionError, KeyError) as exc:
        case['unresolved'] = type(exc).__name__
        if transform is not None:
            # Change integration resolution only. Keep every physical element and source fixed.
            finer=deck.replace('6.4m 0 .5u','6.4m 0 .2u')
            try:
                case.update(measure_runner(finer,tests))
                case['retry_max_step_us']=.2
                del case['unresolved']
            except (TimeoutExpired, RuntimeError, ValueError, AssertionError, KeyError) as retry:
                case['unresolved'] = type(retry).__name__
    return case


def reference_control(model, temperature):
    deck = f"""Isolated channel B propagation control
.lib "{model}"
Vdd supply 0 24
Vs inb 0 PWL(0 .410 1m .410 1.00001m .3845 2m .3845 2.00001m .410)
Xdet 0 0 inb unused out supply TPS3701_TRANS
Runused unused 0 1Meg
Rp supply out 100k
Cp out 0 10p
.temp {temperature}
.tran 0 3m 0 .05u
"""
    tests = dict(release='WHEN V(out)=21.6 RISE=1 TD=1m',
                 sink='WHEN V(out)=.25 FALL=1 TD=2m')
    for name, expr in tests.items():
        deck += f'.meas tran {name} {expr}\n'
    return dict(temperature_C=temperature, **measures(deck, tests))


def port_detector(library, directory):
    data=library.read_bytes()
    assert sha256(data).hexdigest()=='68b25f23f61fbafb9cab1a5e3b2f981ec06fba1888ffc7f6f04339c52c63806f'
    assert data.count(b'{{IF')==data.count(b')}}')==4
    assert data.count(b'D1 1 2 DD1')==1
    model=directory/'tps3701.lib'
    # Fix only the ideal helper diode temperature for LTspice numerical stability.
    model.write_bytes(data.replace(b'{{IF',b'{IF').replace(b')}}',b')}')
                      .replace(b'D1 1 2 DD1',b'D1 1 2 DD1 temp=27'))
    return model


def run(library):
    digest=sha256(library.read_bytes()).hexdigest()
    events=('on before loss','command off','0','0.01','0.1','3','second supply gone','source isolated','startup','clear on','clear late','restart in reset')
    with TemporaryDirectory() as tempdir:
        model=port_detector(library, Path(tempdir))
        jobs=list(product([model],(16.,26.92),(25,70),(.68,1.2),events,[None]))
        jobs+=list(product([model],[26.92],[70],[0.,.68],['0','3'],['clamp open','collector short']))
        jobs+=list(product([model],[26.92],[70],[0.],['0','0.01','0.1'],[None]))
        jobs+=list(product([model],[26.92],[70],[.68],['delay 30','delay 100','delay 200'],[None]))
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(simulate,jobs))
        controls=[reference_control(model,t) for t in (25,70)]
    return dict(reference_controls=controls,model_sha256=digest,source='https://www.ti.com/lit/zip/sbvm551',rows=rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('library',type=Path)
    result=run(parser.parse_args().library.resolve())
    (MODULE/'results/relay-base-clamp.json').write_text(json.dumps(result,indent=1)+'\n')
