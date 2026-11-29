"""Check cold start and brownout of the stored PA permits with the TI supervisor."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from u4_current_limit import MODULE, measures

MODEL_HASH = 'f9d87b389c93bfc4c87c7b7d79c31df2a51045bc69b382fdb123c1dad456b651'
FAULTS = {
    'discharge': '140m 4.6 147m 3.35 152m 3.35 153m 4.6',
    'rail off': '140m 4.6 141m 0 152m 0 153m 4.6',
    'shallow': '140m 4.6 141m 4.45 152m 4.45 153m 4.6',
    'short dip': '140m 4.6 140.001m 3.35 140.003m 3.35 140.004m 4.6',
}


def threshold(sign):
    top = 90.9e3 * (1 + sign * .001)
    bottom = 10e3 * (1 - sign * .001)
    return .405 * (1 + sign * .02) * (1 + top / bottom) + sign * 25e-9 * top


def simulate(job):
    model, ambient, fault, sense, clock = job
    sense_pin = 'div' if sense == 'divider' else 'held'
    edge = '284m 1 284.01m 0 285m 0 285.01m 1' if clock == 'fresh' else ''
    deck = f"""TPS3808G01 held logic brownout
.lib "{model}"
.temp {ambient}
Vheld held 0 PWL(0 0 1m 0 2m 4.6 139m 4.6 {FAULTS[fault]} 290m 4.6)
Rtop held div 90.9k
Rlow div 0 10k
Xsup clr held held {sense_pin} ct TPS3808G01
Rpull held clr 5.1k
Cload clr 0 100p
Cfilter div 0 1n
Varm clk 0 PWL(0 0 1.65m 0 1.66m 1 133m 1 133.01m 0 135m 0 135.01m 1 {edge})
Vdata d 0 1
Bclear rst 0 V=if(V(clr)<.3*V(held),1,0)
Ahv d 0 clk 0 rst 0 hv 0 DFLOP Td=200n
Arun d 0 clk 0 rst 0 run 0 DFLOP Td=200n
.tran 0 288m 0 5u
.save V(held) V(clr) V(hv) V(run)
"""
    checks = {'cold_clr_v':'MAX V(clr) FROM=3m TO=10m',
              'cold_q':'MAX V(hv) FROM=130m TO=132m',
              'powerup_s':'WHEN V(clr)=3 RISE=1 TD=2m',
              'armed':'MIN V(run) FROM=136m TO=139m',
              'cleared_on_return':'MAX V(hv) FROM=278m TO=283m',
              'end_run':'AVG V(run) FROM=286m TO=287m',
              'end_hv':'AVG V(hv) FROM=286m TO=287m',
              'end_clr_v':'MIN V(clr) FROM=286m TO=287m'}
    if fault == 'discharge' and sense == 'divider':
        checks.update(fall_s='WHEN V(clr)=1.2 FALL=1 TD=140m',
                      return_s='WHEN V(clr)=3.22 RISE=1 TD=152m')
    for name, expr in checks.items():
        deck += f'.meas tran {name} {expr}\n'
    return dict(ambient_C=ambient, fault=fault, sense=sense, clock=clock, **measures(deck, checks))


def timing_control(job):
    model, ambient, pf = job
    cap = f'Cct ct 0 {pf}p' if pf else ''
    deck = f"""TPS3808 reference-load timing with a settled supply
.lib "{model}"
.temp {ambient}
Vheld held 0 PWL(0 0 1m 0 2m 3.3)
Vsense sense 0 PWL(0 0 2m .38475 120m .38475 120.001m .42525)
Rpull held clr 100k
Cload clr 0 50p
Xsup clr held held sense ct TPS3808G01
{cap}
.tran 0 250m 0 10u
.save V(clr)
.meas tran before MAX V(clr) FROM=118m TO=119m
.meas tran release_s WHEN V(clr)=1.65 RISE=1 TD=2m
"""
    sample = measures(deck, ('before', 'release_s'))
    delay = sample['release_s']-.120001 if sample['before'] < .4 else None
    return dict(ambient_C=ambient, CT_pF=pf, delay_s=delay, first_release_s=sample['release_s'],
                reset_before_V=sample['before'])


def run(source):
    data = source.read_bytes()
    assert sha256(data).hexdigest() == MODEL_HASH
    lines = data.splitlines(keepends=True)
    # LTspice cannot parse PSpice ERROR() attributes. All nine constants are nonzero.
    excluded = [s for s in lines if s.startswith(b'+ERROR=')]
    assert len(excluded) == 9 and all(s.strip() in {
        b'+ERROR={ERROR('+v+b'==0,"ZERO VALUED COMPONENT")}' for v in (b'1', b'0.7', b'0.3')
    } for s in excluded)
    with TemporaryDirectory() as temp:
        model = Path(temp)/'supervisor.lib'
        model.write_bytes(b''.join(s for s in lines if s not in excluded))
        jobs = list(product([model], (25, 70), FAULTS, ['divider'], ('held', 'fresh')))
        jobs += [(model, t, 'discharge', 'tied high', 'held') for t in (25, 70)]
        with ThreadPoolExecutor(max_workers=3) as pool:
            rows = list(pool.map(simulate, jobs))
            controls = list(pool.map(timing_control, product([model], (25, 70), (0, 130))))
    return dict(model_sha256=MODEL_HASH, source='https://www.ti.com/lit/zip/slim038',
                falling_trip_V=[threshold(-1), threshold(1)],
                release_upper_V=(threshold(1)-25e-9*90.9e3*1.001)*1.03+25e-9*90.9e3*1.001,
                timing_controls=controls, rows=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('library', type=Path)
    result = run(parser.parse_args().library)
    (MODULE/'results/held-logic-reset.json').write_text(json.dumps(result, indent=1)+'\n')
