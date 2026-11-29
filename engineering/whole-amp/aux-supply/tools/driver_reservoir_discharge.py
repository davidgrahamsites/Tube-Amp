"""Compare permanent and fault-switched discharge paths at both relay regulator inputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from relay_base_clamp import MODULE, measures, port_detector, simulate, switch


def reservoir(driver, name, discharge, stimulation, feed_ohm):
    driver=driver.replace(f'Rfeed{name} first in{name} 390',f'Rfeed{name} post in{name} {feed_ohm}')
    if discharge=='passive':
        driver+=f'Rdrain{name} in{name} 0 10k\n'
    elif discharge=='active':
        driver+=f'Rdrain{name} in{name} sink{name} 100\nSdrain{name} sink{name} 0 gate 0 sink\n'
    if stimulation is not None and name=='main':
        start=2+stimulation
        driver+=f'Vshortctl shortctl 0 PWL(0 0 {start:g}m 0 {start+.001:g}m 1)\n'
        driver+='Sfault colmain 0 shortctl 0 isolator\n'
    return driver


def trial(job, measure_runner=measures, feed_ohm=390, both_commands=False):
    model, raw, hot, discharge, event, fault=job
    late=None
    if event.startswith('short at '):
        late=float(event.split()[-1])
        stimulus='3'
    else:
        stimulus=event
    second=switch('b','first','post','clear','110k','200k','22k','47k',
                  'weld' if fault=='feed welded' else None).replace('4.7Meg','33Meg')
    measurements=dict(main_cap_last='AVG V(inmain) FROM=5.8m TO=6.2m',
                      feed_last='AVG V(post) FROM=5.8m TO=6.2m',
                      last_clear='AVG V(clear) FROM=5.8m TO=6.2m',
                      main_cap_before='AVG V(inmain) FROM=1.5m TO=1.9m',
                      feed_before='AVG V(post) FROM=1.5m TO=1.9m',
                      raw_max='MAX (-I(Vsource)) FROM=0 TO=6.2m',
                      raw_final='AVG (-I(Vsource)) FROM=5.8m TO=6.2m',
                      feed_r_loss=f'AVG (V(post,inmain)**2/{feed_ohm}) FROM=5.8m TO=6.2m')
    if both_commands:
        measurements['second_before']='AVG I(Vledbypass) FROM=1.5m TO=1.9m'
        measurements['second_final']='AVG I(Vledbypass) FROM=5.8m TO=6.2m'
    if late is not None:
        measurements['short_peak']=f'MAX I(Vledmain) FROM={2+late:g}m TO=6.2m'
        measurements['short_charge']=f'INTEG I(Vledmain) FROM={2+late:g}m TO=6.2m'
    data=simulate((model,raw,hot,.68,stimulus,'clamp open' if fault=='base clamp open' else None),
                  partial(reservoir,discharge=discharge,stimulation=late,feed_ohm=feed_ohm),measurements,second,measure_runner,
                  bypass_command='command' if both_commands else '0')
    return dict(data,discharge=discharge,event=event,fault=fault)


def run(library):
    events=('on before loss','0','3','clear on','clear late','startup','both cold','restart in reset',
            'partial 1.95','partial 3.35','fresh command','short at 0','short at 0.1','short at 1','short at 3')
    with TemporaryDirectory() as directory:
        model=port_detector(library,Path(directory))
        jobs=list(product([model],(16.,26.92),(25,70),('none','passive','active'),events,[None]))
        jobs+=list(product([model],[26.92],[70],('passive','active'),('startup','short at 3','on before loss'),
                           ('feed welded','base clamp open')))
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(trial,jobs))
    return dict(rows=rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('library',type=Path)
    data=run(parser.parse_args().library.resolve())
    (MODULE/'results/driver-reservoir-discharge.json').write_text(json.dumps(data,indent=1)+'\n')
