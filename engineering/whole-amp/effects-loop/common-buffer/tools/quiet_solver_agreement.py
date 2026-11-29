"""CB-073. Compare the same charged-bank quiet fault in ngspice and LTspice."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from centered_gain import PAIR,PARTS
from integrated_charger import DeckReady
from output_thermal_budget import read,RESULTS
from receiver_tolerances import gain
from regulator_bank import EXE
from winding_event_check import run


def capture(spec,row):
    decks=[]
    def intercept(net):
        decks.append(net)
        raise DeckReady
    sign=row['cap_corner_sign']
    args=((tuple(row['charger_pair_pF']),spec),PAIR,PARTS,sign,row['RISO_ohm'])
    try:
        with patch.object(gain,'_load',intercept):
            run(args)
    except DeckReady:
        pass
    assert len(decks)==1
    net=decks[0].replace('ternary_fcn(','if(').replace('ln(cosh','log(cosh')
    assert net.count('Rd d di Rtemp {50m/(a)}')==2
    net=net.replace('Rd d di Rtemp {50m/(a)}','Rd d di {50m/(a)} tc=2.112e-3,3.6244e-5')
    return net.replace('.MODEL Rtemp RES (TC1=2.112e-3, TC2=3.6244e-5)','* Rd tc on each instance')


def measurement_deck(net, step, *, extend_endpoint=False):
    deck=net.rsplit('.end',1)[0]+f'''.options plotwinsize=0
.tran 0 15u 0 {step}n
.save V(mix)
.meas tran quiet_hi MAX V(mix)
.meas tran quiet_lo MIN V(mix)
.meas tran quiet_end FIND V(mix) AT=15u
.end
'''
    if extend_endpoint:
        # Put the witness inside the simulated interval. Keep the original scoring window.
        deck = deck.replace('.tran 0 15u 0', '.tran 0 15.01u 0')
        for operation in ('MAX', 'MIN'):
            deck = deck.replace(f'{operation} V(mix)\n', f'{operation} V(mix) FROM=0 TO=15u\n')
    return deck


def compare(job, *, timeout_s=120, extend_endpoint=False):
    net, row, step = job
    deck = measurement_deck(net, step, extend_endpoint=extend_endpoint)
    with TemporaryDirectory(prefix='renegade-quiet-') as td:
        path=Path(td)/'quiet.cir'
        path.write_text(deck)
        result=subprocess.run([EXE,'-b',str(path)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout_s)
        log=path.with_suffix('.log').read_bytes().decode('utf-16le')
        if result.returncode or any(m in log.lower() for m in ('fatal error','timestep too small','simulation failed')):
            raise RuntimeError(log[-1200:])
        def value(name):
            match=re.search(rf'^{name}:.*?=\s*([-+.]?[\d.]+(?:e[-+]?\d+)?)',log,re.M|re.I)
            if not match:
                raise RuntimeError(f'Missing measurement {name}. '+log[-800:])
            return float(match[1])
        value('quiet_end')
        peak=max(abs(value('quiet_hi')),abs(value('quiet_lo')))
    return dict(shorted=row['shorted'],temp_C=row['forced_temp_C'],coupling=row['coupling'],
                source_sign=row['source_sign'],cap_sign=row['cap_corner_sign'],step_ns=step,ltspice_V=peak,
                ngspice_V=row['quiet_peak_V'],difference_V=peak-row['quiet_peak_V'],deck_sha256=sha256(deck.encode()).hexdigest())


if __name__=='__main__':
    sic,diode=sys.argv[1:3]
    reference=read('winding-witness-395-825')['quiet']
    jobs=[]
    for leg,temp in product('AB',(-25,85)):
        row=max((r for r in reference if r['shorted']==leg and r['forced_temp_C']==temp),key=lambda r:r['quiet_peak_V'])
        data=(leg,'quiet',row['source_sign'],None,30,row['coupling'],1)
        spec=(sic,diode,'charged',temp,row['terminal_pF'],row['bleed_kohm'],data)
        net=capture(spec,row)
        jobs.extend((net,row,step) for step in (1,.25))
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(compare,jobs))
    (RESULTS/'quiet-solver-agreement.json').write_text(json.dumps(dict(rows=rows),indent=1)+'\n')
