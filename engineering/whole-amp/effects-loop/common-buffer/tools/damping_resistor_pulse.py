"""CB-076. Measure full stored-energy discharge into a persistent local short."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from regulator_bank import EXE
from output_thermal_budget import RESULTS


def run(job):
    bulk,ceramic,damp,esr,step=job
    net=f'''Charged Panasonic bank and eight parallel ceramic branches
Cbulk cb 0 {bulk}u IC=2.16
Rdampb cb b {damp}
Resrb b bb {max(.00001,esr)}
Lbulk bb short 10n
Ccer cc 0 {ceramic}u IC=2.16
Rdampc cc c {damp}
Resrc c ce .00375
Lcer ce short .25n
Lfault short switch 4n
Rfault switch 0 .05
Ilimit 0 short PWL(0 0 50n .195)
.options plotwinsize=0
.tran 0 12m 0 {step}n uic
.save V(cb) V(b) V(cc) V(c)
.meas tran bulkpeak MAX (V(cb,b)*V(cb,b)/{damp})
.meas tran ceramicpeak MAX (V(cc,c)*V(cc,c)/{damp})
.meas tran bulkenergy INTEG (V(cb,b)*V(cb,b)/{damp})
.meas tran ceramicenergy INTEG (V(cc,c)*V(cc,c)/{damp})
.meas tran last FIND V(cb) AT=12m
.end
'''
    with TemporaryDirectory(prefix='renegade-damping-') as td:
        path=Path(td)/'bank.cir'
        path.write_text(net)
        done=subprocess.run([EXE,'-b',str(path)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
        log=path.with_suffix('.log').read_bytes().decode('utf-16le')
        if done.returncode or 'Fatal Error' in log or 'Timestep too small' in log:
            raise RuntimeError(log[-1200:])
        def value(name):
            line=next(l for l in log.splitlines() if l.startswith(name+':'))
            return float(re.search(r'=\s*([-+.\deE]+)',line)[1])
        end=value('last')
        assert end<.011
        return dict(bulk_uF=bulk,ceramic_uF=ceramic,added_ohm=damp,bulk_ESR_ohm=esr,step_ns=step,
                initial_J=.5*(bulk+ceramic)*1e-6*2.16**2,bulk_group_peak_W=value('bulkpeak'),
                ceramic_group_peak_W=value('ceramicpeak'),bulk_group_J=value('bulkenergy'),
                ceramic_group_J=value('ceramicenergy'),end_V=end)


if __name__=='__main__':
    jobs=list(product((2640,3960),(8,21.12),(.18,.22),(0,.018),(100,)))
    jobs.extend((3960,21.12,.18,0,step) for step in (50,20))
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(run,jobs))
    (RESULTS/'damping-resistor-pulse.json').write_text(json.dumps(dict(rows=rows),indent=1)+'\n')
