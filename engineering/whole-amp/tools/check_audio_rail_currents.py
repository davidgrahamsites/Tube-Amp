"""Extract warm DC source demands from the CB-197 coupled amplifier at fixed rails."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from check_normal_signal_chain import AMP, BOARD, build, change, loop
import spice_runtime as sp

RAILS = {'plate':'vmain', 'screen':'vscreen', 'pre':'vpre', 'bias':'vbias', 'pa':'vrec',
         'plus15':'vlv','minus15':'vneg'}


def measure(job):
    net = build(job)
    net = change(net,'.options method=trap maxord=2','.options method=gear maxord=2')
    sp.load(net)
    sp.cmd('op')
    sp.cmd('save v(speaker) '+' '.join('i('+n+')' for n in RAILS.values()))
    end = .096
    sp.cmd(f'tran 3.472222222u {end} .075 3.472222222u')
    t=np.asarray(sp.vector('time'))
    if t[-1] < end-1e-9:
        raise ValueError('Truncated rail current capture')
    theta=np.arange(2560)/256
    grid=end+(theta-10)/1000
    currents={}
    for rail,name in RAILS.items():
        wave=-np.interp(grid,t,sp.vector('i('+name+')'))
        earlier=-np.interp(grid-.01,t,sp.vector('i('+name+')'))
        currents[rail]=dict(mean_A=float(wave.mean()),rms_A=float(np.sqrt(np.mean(wave**2))),
                            minimum_A=float(wave.min()),maximum_A=float(wave.max()),
                            prior_mean_delta_A=float(wave.mean()-earlier.mean()))
    v=np.interp(grid,t,sp.vector('v(speaker)'))
    fundamental=abs(2*np.mean(v*np.exp(-2j*np.pi*theta)))
    return dict(channel=job[3],pickup_mVpk=job[4],speaker_fundamental_W=fundamental**2/16,currents=currents)


def child(job):
    data=subprocess.check_output([sys.executable,__file__,'--worker',json.dumps(job)],timeout=260)
    return json.loads(data.splitlines()[-1])


if __name__=='__main__':
    if sys.argv[1:2]==['--worker']:
        print(json.dumps(measure(json.loads(sys.argv[2])),allow_nan=False))
    else:
        import argparse
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('sic')
        parser.add_argument('diode')
        args=parser.parse_args()
        with TemporaryDirectory() as tmp:
            xml=Path(tmp)/'main.xml'
            subprocess.run([loop.CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(BOARD)],check=True)
            jobs=[[args.sic,args.diode,str(xml),ch,mv,1,1000,288] for ch,mv in
                  [('clean',0),('clean',9),('dirty',.63),('clean',18)]]
            with ThreadPoolExecutor(max_workers=3) as pool:
                rows=list(pool.map(child,jobs))
        (AMP/'simulation/audio-rail-currents.json').write_text(json.dumps(dict(checkpoint='CB-198',rows=rows),indent=2)+'\n')
