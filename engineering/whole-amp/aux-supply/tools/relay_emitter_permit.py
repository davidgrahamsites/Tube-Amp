"""Test a separate normally-off return for each optically isolated relay driver."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from relay_base_clamp import MODULE, port_detector, simulate


def emitter_return(driver, name, threshold, welded):
    node = 'e'+name
    driver = driver.replace(f'base{name} 0 2N3904', f'base{name} {node} 2N3904')
    # Collector leakage and collector-emitter shorts must end on the real emitter.
    driver = driver.replace(f'Bleak{name} col{name} 0',f'Bleak{name} col{name} {node}')
    driver = driver.replace(f'30u*limit(V(col{name}),0,1)', f'30u*limit(V(col{name},{node}),0,1)')
    driver = driver.replace(f'Rfault{name} col{name} 0',f'Rfault{name} col{name} {node}')
    return driver + f"""
Dprotect{name} {node} base{name} protect{name}
.model protect{name} D(Is=2p Rs=2 Cjo=3p)
""" + series_switch(name, node, '0', threshold, welded)


def collector_return(driver, name, threshold, welded):
    node = 'inner'+name
    # Keep the LED and shunt at the outer drain. Move only the NPN and its
    # collector fault paths to the source. Restore the grounded emitter.
    for element in ('Qcmd','Bleak','Rfault'):
        driver = driver.replace(f'{element}{name} col{name}', f'{element}{name} {node}')
    driver = driver.replace(f'30u*limit(V(col{name})', f'30u*limit(V({node})')
    return driver + f'Rsource{name} {node} 0 47k\n' + series_switch(
        name, 'col'+name, node, threshold, welded)


def series_switch(name, drain, source, threshold, welded):
    return f"""
Rstop{name} clear permit{name} 100
Rgs{name} permit{name} 0 2.2Meg
Cgs{name} permit{name} {source} 580p
Cgd{name} permit{name} {drain} 50p
Cds{name} {drain} {source} 25p
Mreturn{name} {drain} permit{name} {source} {source} trial{name}
.model trial{name} NMOS(Level=1 Vto={threshold} Kp=18 Rd=.02 Rs=.02 Is=10p)
Boffleak{name} {drain} {source} I=10u*limit(V({drain},{source}),0,1)
Rshort{name} {drain} {source} {'.02' if welded and name=='main' else '1T'}
"""


def shunted_collector(driver,name,threshold,welded,shunt_nf):
    driver=collector_return(driver,name,threshold,welded)
    return driver + f'Coptical{name} adj{name} col{name} {shunt_nf}n Rser=.1\n'


def trial(job):
    model, location, temperature, threshold, raw, event, fault, shunt_nf = job
    emitter = location == 'emitter'
    transform=partial(emitter_return if emitter else collector_return,
                      threshold=threshold,welded=fault=='series welded')
    if shunt_nf:
        transform=partial(shunted_collector,threshold=threshold,welded=fault=='series welded',shunt_nf=shunt_nf)
    vgs='V(permitmain)' if emitter else 'V(permitmain,innermain)'
    tests=dict(gate_peak='MAX V(permitmain)', gate_high='MAX '+vgs, gate_low='MIN '+vgs,
               fet_vds='MAX '+('V(emain)' if emitter else 'V(colmain,innermain)'),
               reverse_be='MAX '+('V(emain,basemain)' if emitter else '(-V(basemain))'),
               last_clear='AVG V(clear) FROM=5.6m TO=6.2m',
               clear_edge_charge='INTEG I(Vledmain) FROM=2m TO=2.02m',
               post_command='MAX I(Vledmain) FROM=5m TO=6.2m',
               early_current='MAX I(Vledmain) FROM=1.51m TO=2.99m')
    data=simulate((model,raw,temperature,.68,event,fault),transform,tests)
    return dict(location=location,shunt_nF=shunt_nf,threshold_V=threshold,**data)


def run(library):
    events=('on before loss','command off','0','0.01','3','clear on','clear late',
            'startup','restart in reset','both cold','partial 1.95','partial 3.35',
            'second supply gone','source isolated','fresh command','release after false')
    with TemporaryDirectory() as directory:
        model=port_detector(library,Path(directory))
        jobs=list(product([model],('emitter','collector'),(25,70),(.65,1.45),(16.,26.92),events,[None],[0]))
        jobs+=list(product([model],('emitter','collector'),[70],[.65],[26.92],('startup','clear late','partial 3.35'),
                           ('series welded','collector short','clamp open'),[0]))
        jobs+=list(product([model],['collector'],(25,70),(.65,1.45),(16.,26.92),
                           ('clear late','on before loss','fresh command','both cold','partial 3.35'),
                           [None],(4.2,5.2)))
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(trial,jobs))
    return dict(source='https://www.aosmd.com/sites/default/files/res/datasheets/AO3400A.pdf',
                model='Level 1 MOS with independent constant gate/drain capacitance and leakage sensitivities',
                rows=rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('library',type=Path)
    result=run(parser.parse_args().library.resolve())
    (MODULE/'results/relay-emitter-permit.json').write_text(json.dumps(result,indent=1)+'\n')
