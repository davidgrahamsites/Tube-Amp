"""Recover the steady powered low-line idle bias before linearizing the feedback loop."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_output_copper_drive import SIM, SP, baseline, replay_winding

NODES=('b_main','b_pre','screen_limited','bias_grid','ot_pa','ot_pb','pa_w','pb_w',
       'el34_ga','el34_gb','el34_sa','el34_sb','k_a','k_b','sense_a','sense_b','speaker')


def at_idle(deck,end,factor,rp,r4,r8,*,include_power=False):
    deck,count=re.subn(r'(?m)^Bsource PICKUP 0 V=.*$','Vpickup PICKUP 0 0',deck)
    assert count==1
    SP.load(deck)
    SP.cmd('option itl4=300')
    SP.cmd('save '+' '.join('v('+n+')' for n in NODES))
    step=2e-5
    SP.cmd(f'tran {step} {end} {end-.205} {step}')
    t=np.asarray(SP.vector('time'))
    assert t[0]<=end-.2 and t[-1]>=end-1e-9
    grid=end-.2+np.arange(20000)/1e5
    wave={n:np.interp(grid,t,SP.vector('v('+n+')')) for n in NODES}
    assert all(np.isfinite(v).all() for v in wave.values())
    SP.cmd('destroy all')
    windows=[]
    for offset in (0,10000):
        w={n:v[offset:offset+10000] for n,v in wave.items()}
        means={k:float(np.mean(v)) for k,v in w.items()}
        valves=[]
        for side in 'ab':
            ip=(w['p'+side+'_w']-w['ot_p'+side])/rp
            ig2=(w['screen_limited']-w['el34_s'+side])/1874.
            ik=w['sense_'+side]  # Each cathode sense resistor is 1 ohm.
            valves.append(dict(valve='V5' if side=='a' else 'V6',
                               plate_A=float(ip.mean()),screen_A=float(ig2.mean()),cathode_A=float(ik.mean()),
                               current_balance_A=float((ip+ig2-ik).mean())))
            if include_power:
                valves[-1]['plate_dissipation_W']=float(np.mean(ip*(w['ot_p'+side]-w['k_'+side])))
                valves[-1]['screen_dissipation_W']=float(np.mean(ig2*(w['el34_s'+side]-w['k_'+side])))
        windows.append(dict(mean_V=means,valves=valves))
    return dict(step_s=step,end_s=float(t[-1]),deck_sha256=sha256(deck.encode()).hexdigest(),windows=windows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    models=tuple(vars(parser.parse_args()).values())
    source=SIM/'preamp-winding-restart.json'
    rows=json.loads(source.read_text())['rows']
    original,=[r for r in rows if r['mains_V']==198 and r['params']['preload_ohm']==96900]
    assert original['params']['screen_feeds_ohm']==[1874,1874]
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([baseline.amp.loop.CLI,'sch','export','netlist','--format','kicadxml',
                        '-o',xml,str(baseline.amp.BOARD)],check=True)
        result=replay_winding(original,'drawing_copper',models,xml,at_idle)
    record=dict(checkpoint='CB-364',hardware_verified=False,mains_V=result['mains_V'],
                source_sha256={source.name:sha256(source.read_bytes()).hexdigest()},
                original_deck_sha256=original['deck_sha256'],**result['trace'])
    (SIM/'output-low-line-idle.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
