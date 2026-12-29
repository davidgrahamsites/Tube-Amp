"""Retry the open cathode bypass capacitor with a gradual input and a smooth knee."""
import argparse
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from check_cathode_current_limit import amp, simulate


def test(job):
    base, bav, soft, early = job
    def prefix(deck):
        sp = amp.sp
        sp.load(deck)
        sp.cmd('option itl4=300')
        sp.cmd('save v(kdiff) v(sense_b)')
        sp.cmd('tran 5.208333333333333e-6 .28 0 5.208333333333333e-6')
        times = np.asarray(sp.vector('time'))
        diff = np.asarray(sp.vector('v(kdiff)'))
        cathode = np.asarray(sp.vector('v(sense_b)'))
        assert len(times) and np.isfinite(diff).all()
        last = times>=max(0,times[-1]-.05)
        value = dict(last_saved_s=float(times[-1]),target_s=.28,min_branch_V=float(min(diff)),
                     max_branch_V=float(max(diff)),max_branch_time_s=float(times[diff.argmax()]),
                     last_50ms_cathode_mA=float(1000*np.trapezoid(cathode[last],times[last])/
                                                (times[last][-1]-times[last][0])))
        sp.cmd('destroy all')
        return value
    def transform(deck):
        old = 'VSOURCE PICKUP 0 DC 0 AC 1 SIN(0 1.0 1000)'
        assert deck.count(old+'\n') == 1,old
        deck = deck.replace(old,'Bsource PICKUP 0 V=min(1,max(0,(time-.04)/.1))*sin(6283.185307179586*time)')
        if soft:
            a = '0.125/(1.5+1.25)*V(K_B,sense_B)'
            x = f'(({a})+sqrt(({a})^2+.0005^2))/2'
            old_limit = f'min(0.125,max(0,{a}))'
            assert deck.count(old_limit) == 2
            deck = deck.replace(old_limit,f'((.125+({x})-sqrt((.125-({x}))^2+.0005^2))/2)')
        return deck.replace('.end\n','.options method=gear maxord=2 reltol=.0005 gmin=1e-10 rshunt=1e12 cshunt=1e-14\n.end\n')
    row = simulate((base,bav,1.5,.125,True),branch_fault=('B','cap_open'),external_network=transform,
                   trace_probe=prefix if early else None)
    return dict(smooth_knee_A=.0005 if soft else 0,**row)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav'):
        parser.add_argument(name)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs = [(((args.sic,args.diode),xml,f'B_cap_open_smooth{int(soft)}',1.1,1000,0,192),args.bav,soft,early)
                for soft in (False,True) for early in (False,True)]
        with ProcessPoolExecutor(max_workers=2) as pool:
            rows = list(pool.map(test,jobs))
    output = amp.AMP/'simulation/cathode-open-cap.json'
    output.write_text(json.dumps(dict(checkpoint='CB-245',rows=rows,hardware_verified=False),indent=1)+'\n')
