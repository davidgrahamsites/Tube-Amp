"""Test the manufacturer's unidirectional SMBJ33A model across one cathode branch."""
import argparse
import hashlib
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from check_cathode_current_limit import amp, simulate

SHA='7da9c2c9b26774d03ca77febc645e5233b281c6900eb82ec13a4fd3ef8ae1072'


def read_model(path):
    data=Path(path).read_bytes()
    assert hashlib.sha256(data).hexdigest()==SHA
    # The source remains intact on disk. Omit its PSpice reader command.
    return '\n'.join(line for line in data.decode().splitlines()
                     if line.strip().lower()!='.simulator default')


def dc_reference(model):
    sp=amp.sp
    rows=[]
    for current in (.001,11.3,-.125):
        sp.load(f'SMBJ33A static terminal check\nIforce 0 terminal {current}\nDclamp 0 terminal SMBJ33A\n{model}\n.end\n')
        start=len(sp.logs)
        sp.cmd('op')
        rows.append(dict(current_A=current,terminal_V=sp.vector('v(terminal)')[0],
                         warnings=[l for l in sp.logs[start:] if 'warning' in l.lower() or 'ignor' in l.lower()]))
        sp.cmd('destroy all')
    return rows


def simulate_fault(job):
    base,bav,tvs,state=job
    def add(deck):
        model=read_model(tvs)
        old='VSOURCE PICKUP 0 DC 0 AC 1 SIN(0 1.0 1000)'
        assert deck.count(old+'\n')==1
        deck=deck.replace(old,'Bsource PICKUP 0 V=min(1,max(0,(time-.04)/.1))*sin(6283.185307179586*time)')
        return deck.replace('.end\n',f'Vtvs sense_B aclamp 0\nDguard aclamp K_B SMBJ33A\n{model}\n.options method=gear maxord=2 reltol=.0005 gmin=1e-10 rshunt=1e12 cshunt=1e-14\n.end\n')
    def capture(deck):
        sp=amp.sp
        start=len(sp.logs)
        sp.load(deck)
        sp.cmd('option itl4=300')
        sp.cmd('save v(k_b) v(sense_b) i(vtvs)')
        sp.cmd('tran 5.208333333333333e-6 1.6 0 5.208333333333333e-6')
        t=np.asarray(sp.vector('time'))
        k=np.asarray(sp.vector('v(k_b)'))
        sense=np.asarray(sp.vector('v(sense_b)'))
        amps=np.asarray(sp.vector('i(vtvs)'))
        differential=k-sense
        power=-differential*amps
        last=t>=t[-1]-.1
        assert t.size>1 and last.sum()>1 and np.isfinite(power).all()
        avg=lambda a:float(np.trapezoid(a[last],t[last])/(t[last][-1]-t[last][0]))
        row=dict(last_s=float(t[-1]),complete=bool(t[-1]>=1.6-1.e-8),
                 min_branch_V=float(min(differential)),max_branch_V=float(max(differential)),
                 max_abs_tvs_A=float(max(abs(amps))),max_tvs_W=float(max(power)),
                 final_avg_tvs_W=avg(power),final_avg_cathode_mA=avg(sense)*1000,
                 terminal_energy_J=float(np.trapezoid(power,t)),
                 warnings=list(dict.fromkeys(l for l in sp.logs[start:] if 'unrecognized' in l.lower() or 'ignored' in l.lower())))
        sp.cmd('destroy all')
        return row
    return dict(fault=state,**simulate((base,bav,1.5,.125,True),branch_fault=None if state=='intact' else ('B',state),
                                      external_network=add,trace_probe=capture))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav','tvs'):parser.add_argument(name)
    args=parser.parse_args()
    dc=dc_reference(read_model(args.tvs))
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs=[(((args.sic,args.diode),xml,state,1.1,1000,0,192),args.bav,args.tvs,state)
              for state in ('cap_open','open','intact')]
        with ProcessPoolExecutor(max_workers=3) as pool:rows=list(pool.map(simulate_fault,jobs))
    dest=amp.AMP/'simulation/cathode-clamp.json'
    dest.write_text(json.dumps(dict(checkpoint='CB-247',model_sha256=SHA,dc=dc,rows=rows,
                                    hardware_verified=False),indent=1)+'\n')
