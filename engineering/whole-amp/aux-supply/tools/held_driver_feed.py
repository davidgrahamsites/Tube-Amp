"""Exercise both raw-fed relay regulators with the low-side commands stuck on."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from u4_cutoff_veto import MODULE, REFERENCE, measures


def switch(name, source, drain, monitor, upper, lower, drive, bleed, fault):
    """A grounded shunt reference pulls the PMOS gate away from its source."""
    short = f'Rshort{name} {source} {drain} .02' if fault == 'weld' else ''
    top = '1T' if fault == 'sense open' else upper
    return f"""
Rt{name} {monitor} ref{name} {top}
Rb{name} ref{name} 0 {lower}
Rf{name} {drain} ref{name} 4.7Meg
Xa{name} cath{name} ref{name} 0 ATL431A_TRANS
Rp{name} {source} g{name} {drive}
Rs{name} g{name} cath{name} {drive}
Cgs{name} {source} g{name} 75p
Cgd{name} g{name} {drain} 12p
Dz{name} g{name} {source} clamp
Sp{name} {source} {drain} {source} g{name} pfet
Db{name} {drain} {source} body
Bl{name} {source} {drain} I=2u*limit(V({source},{drain}),0,1)
Rd{name} {drain} 0 {bleed}
{short}
"""


def driver(name, command, dropout=1.68):
    # Piecewise terminal current including dropout, 110 ohm programming resistor and LED.
    # Test the TI regulator separately at a fixed input and through a voltage collapse.
    return f"""
Rfeed{name} post in{name} 390
Cin{name} in{name} 0 100n Rser=.1
Breg{name} in{name} adj{name} I={command}*limit((V(in{name},adj{name})-{dropout})/110,0,.0114)
Dled{name} adj{name} cathled{name} optical
Vled{name} cathled{name} sw{name} 0
Rcommand{name} sw{name} 0 .1
"""


def trial(job, late_ms=None, dropout=1.68):
    library, raw, temp, rail, residual, bypass, fault = job
    held = '4.6'
    twelve = '12'
    if rail == 'held':
        held = f'PWL(0 4.6 2m 4.6 2.01m {residual} 6m {residual} 6.01m 4.6)'
    elif rail == '12V':
        twelve = 'PWL(0 12 2m 12 2.01m 0 6m 0 6.01m 12)'
    elif rail == 'startup':
        held = 'PWL(0 0 2m 0 5m 4.6)'
    raw_wave = f'PWL(0 0 1m {raw})' if rail == 'startup' else str(raw)
    deck = f"""Independent held-rail relay feed
.lib "{REFERENCE}"
.lib "{library}"
Vraw raw 0 {raw_wave}
V12 twelve 0 {twelve}
Vheld held 0 {held}
.model pfet SW(Ron=20 Roff=1e11 Vt=1.6 Vh=.05)
.model clamp D(Bv=15 Ibv=5m Cjo=100p)
.model body D(Is=2p)
.model optical D(Is=1e-15 N=3.5 Rs=8)
"""
    deck += switch('a', 'raw', 'first', 'twelve', '33.2k','10k','4.7k','10k',None)
    deck += switch('b', 'first','post','held','13k','20k','22k','47k',fault)
    deck += 'Rwtop post witness 100k\nRwlow witness 0 10k\nCw witness 0 15p\n'
    command = '1'
    if late_ms is not None:
        deck += f'Vlate late 0 PWL(0 0 {2.01+late_ms:.6f}m 0 {2.011+late_ms:.6f}m 1)\n'
        command = 'V(late)'
    deck += driver('main', command, dropout) + driver('bypass', int(bypass), dropout)
    deck += f'.temp {temp}\n.options method=gear plotwinsize=0\n.tran 0 8m 0 .5u\n'
    tests = dict(before='AVG I(Vledmain) FROM=1.5m TO=1.9m',
                 end='AVG I(Vledmain) FROM=7m TO=7.8m',
                 undriven='MAX I(Vledbypass) FROM=1.5m TO=1.9m',
                 final_bus='AVG V(post) FROM=7m TO=7.8m',
                 supply_extra='AVG (I(Rpb)+I(Rdb)) FROM=7m TO=7.8m',
                 logic_extra='AVG I(Rtb) FROM=7m TO=7.8m',
                 regulator_headroom='AVG V(inmain,adjmain) FROM=7m TO=7.8m',
                 valley='MAX I(Vledmain) FROM=4.5m TO=5.5m',
                 valley_bus='MAX V(post) FROM=4.5m TO=5.5m',
                 gate_max='MAX V(first,gb)')
    if late_ms is not None:
        tests.update(late_peak='MAX I(Vledmain) FROM=2.01m TO=5.99m',
                     late_charge='INTEG I(Vledmain) FROM=2.01m TO=5.99m')
    elif rail == 'startup':
        tests.update(below_two='MAX I(Vledmain) FROM=0 TO=3.30m',
                     pickup='WHEN I(Vledmain)=.001 RISE=1 TD=2m')
    elif fault is None:
        tests.update(last_led='WHEN I(Vledmain)=10u FALL=LAST TD=2m',
                     bus_lost='WHEN V(witness)=1.25 FALL=1 TD=2m')
    for name, expr in tests.items():
        deck += f'.meas tran {name} {expr}\n'
    return dict(command_delay_ms=late_ms, dropout_V=dropout, raw_V=raw,ambient_C=temp,loss=rail,held_floor_V=residual,
                bypass_enabled=bypass,fault=fault,**measures(deck,tests))


def run(library):
    digest=sha256(library.read_bytes()).hexdigest()
    assert digest=='52c881eccf05988114f34e1a78033215476cc24d3a5836df7640bd21a96d99f3'
    jobs=[]
    for raw,temp,bypass in product((16.,26.92),(25,70),(False,True)):
        for floor in (0,1.95,3.35):
            jobs.append((library,raw,temp,'held',floor,bypass,None))
        for rail in ('12V','startup'):
            jobs.append((library,raw,temp,rail,None,bypass,None))
        for fault in ('weld','sense open'):
            jobs.append((library,raw,temp,'held',0,bypass,fault))
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(trial,jobs))
        # Both commands initially off. Assert main only after the commanded held-rail collapse.
        delayed_jobs=product((16.,26.92),(.01,.1,1,3),(0.,1.68))
        def delayed(job):
            raw, delay, dropout=job
            return trial((library,raw,70,'held',0,False,None),delay,dropout)
        delayed_rows=list(pool.map(delayed,delayed_jobs))
    check_deck = f'''LM317L TI floating current-source control
.lib "{library}"
Vinput src 0 PWL(0 16 2m 16 2.01m 0 6m 0)
R390 src pin 390
Cin pin 0 100n
Xreg pin adj out LM317L_TRANS
Rset out adj 110
Dled adj mon optical
.model optical D(Is=1e-15 N=3.5 Rs=8)
Vmon mon 0 0
.tran 0 6m 0 1u
.meas tran settled AVG I(Vmon) FROM=1m TO=1.9m
.meas tran source AVG (-I(Vinput)) FROM=1m TO=1.9m
.meas tran headroom AVG V(pin,out) FROM=1m TO=1.9m
.meas tran off MAX I(Vmon) FROM=5m TO=5.8m
'''
    control=measures(check_deck, ('settled','source','headroom','off'))
    return dict(late_commands=delayed_rows, lm317l_control=control, lm317l_sha256=digest, atl431_sha256=sha256(REFERENCE.read_bytes()).hexdigest(),
                lm317l_source='https://www.ti.com/lit/zip/snvmaw3', rows=rows)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('library',type=Path)
    result=run(parser.parse_args().library.resolve())
    (MODULE/'results/held-driver-feed.json').write_text(json.dumps(result,indent=1)+'\n')
