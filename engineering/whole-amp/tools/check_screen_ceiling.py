"""Test a series screen-voltage ceiling with the full transformer and tube load."""
from concurrent.futures import ProcessPoolExecutor
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import check_coupled_main_supply as amp

ORIGINAL = amp.assembly
BASE = amp.AMP/'simulation/operating-point-matched.json'


def screen_ceiling_deck(net, ceiling, screen):
    for name,side in [('R41','A'),('R42','B')]:
        old = f'{name} B_SCREEN EL34_S{side} {screen}'
        assert net.count(old+'\n') == 1
        net = net.replace(old+'\n',old.replace('B_SCREEN','screen_limited')+'\n')
    assert net.count('\n.end\n') == 1
    return net.replace('.end\n',f'Bdrop B_SCREEN screen_limited V=max(0,V(B_SCREEN)-{ceiling})\n.end\n')


def simulate(job, *, trim=25000):
    models, xml, ceiling, case, line, drive, duration, steps = job
    screen = 2200
    def insert(*args):
        return screen_ceiling_deck(ORIGINAL(*args),ceiling,screen)
    with patch.object(amp,'assembly',insert):
        result = amp.solve([*models,xml,0 if drive==0 else 1,220,line,True,False,
                            duration,steps,drive,'372JX',trim,screen,True])
    # The reference solver uses B_SCREEN for resistor drop. Correct this for the
    # trial's different upstream node and measure the series element from KCL.
    sp=amp.sp
    t=np.asarray(sp.vector('time'))
    for key,stop in [('prior',duration-.1),('final',duration)]:
        times=stop+(np.arange(12800)/128-100)*.001
        raw=np.interp(times,t,sp.vector('v(b_screen)'))
        limited=np.minimum(raw,ceiling)
        total=np.zeros_like(raw)
        for side in 'ab':
            pin=np.interp(times,t,sp.vector('v(el34_s'+side+')'))
            amps=(limited-pin)/screen
            result[key][side]['screen_resistor_W']=float(np.mean(amps**2)*screen)
            total+=amps
        result[key]['screen_pass_W']=float(np.mean((raw-limited)*total))
        result[key]['screen_pass_peak_W']=float(np.max((raw-limited)*total))
    sp.cmd('destroy all')
    return dict(ceiling_V=ceiling,case=case,simulation=result)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic');parser.add_argument('diode')
    args=parser.parse_args()
    baseline=next(r for r in json.loads(BASE.read_text())['rows']
                  if r['screen_ohm']==2200 and r['trim_ohm']==25000)
    low_drive=baseline['trials'][-1]['pickup_mVpk']
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        cases=[('low_25W',.9,low_drive,2.4,128),('high_idle',1.1,0,1.6,96),
               ('high_18mV',1.1,18,1.6,128),('high_200mV',1.1,200,1.2,192)]
        jobs=[((args.sic,args.diode),xml,ceiling,*case) for ceiling in (400,425) for case in cases]
        with ProcessPoolExecutor(max_workers=3) as pool:
            rows=list(pool.map(simulate,jobs))
    (amp.AMP/'simulation/screen-ceiling.json').write_text(json.dumps(dict(checkpoint='CB-221',
         screen_ohm=2200,trim_ohm=25000,rows=rows,physical_series_device_selected=False),indent=1)+'\n')
