"""Trace the two loaded EL34 drives and test a bounded screen-referenced bias correction."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import argparse
import json
import subprocess

import numpy as np
from check_screen_ceiling import amp, ORIGINAL, screen_ceiling_deck


def phase_stats(v):
    spectrum=np.fft.rfft(v-v.mean())
    return dict(mean_V=float(v.mean()),min_V=float(v.min()),max_V=float(v.max()),
                fundamental_Vpk=float(2*abs(spectrum[100])/len(v)))


def run(job, *, add_network=None, extra_nodes=(), duration=1.6,
        screen_resistance=2200, ceiling=375, trim=25000, nominal_mains=220,
        cathode_sense=('k_a','k_b'), trace_probe=None):
    models,xml,case,line,drive,coefficient,steps=job
    digest=''
    def build(*args):
        nonlocal digest
        net=screen_ceiling_deck(ORIGINAL(*args),ceiling,screen_resistance)
        for ref,side in [('R33','A'),('R34','B')]:
            old=f'{ref} GRID_{side}_FEED BIAS_OUT 220000.0'
            assert net.count(old+'\n')==1
            net=net.replace(old,old.replace('BIAS_OUT','bias_grid'))
        net=net.replace('.end\n',f'Btracking bias_grid BIAS_OUT V=min(10,{coefficient}*V(B_SCREEN,screen_limited))\n.end\n')
        # Both cathode sense resistances are 1 ohm in this circuit.
        assert all(f'{ref} K_{side} 0 1.0\n' in net for ref,side in [('R110','A'),('R111','B')])
        if add_network is not None:
            net=add_network(net)
        digest=sha256(net.encode()).hexdigest()
        return net
    if trace_probe:
        net = build(*models,xml,int(drive!=0),nominal_mains,line,True,False,drive,'372JX',trim,screen_resistance)
        return dict(case=case,deck_sha256=digest,trace=trace_probe(net))
    extra=['bias_grid','pi_p1','pi_p2','mix_out','grid_a_feed','grid_b_feed','screen_limited']
    with patch.object(amp,'assembly',build):
        result=amp.solve([*models,xml,int(drive!=0),nominal_mains,line,True,False,duration,steps,
                          drive,'372JX',trim,screen_resistance,True],extra_nodes=[*extra,*extra_nodes])
    sp=amp.sp
    t=np.asarray(sp.vector('time'))
    for key,stop in [('prior',duration-.1),('final',duration)]:
        times=stop+(np.arange(12800)/128-100)*.001
        def volts(node):
            return np.interp(times,t,sp.vector('v('+node+')'))
        window=result[key]
        for node in extra_nodes:
            window[node]=phase_stats(volts(node))
        window['mix']=phase_stats(volts('mix_out'))
        window['bias_grid']=phase_stats(volts('bias_grid'))
        for side,plate in [('a','pi_p1'),('b','pi_p2')]:
            v=window[side]
            cathode=volts('k_'+side)
            gk=volts('el34_g'+side)-cathode
            ig=np.maximum(gk+1,0)**1.5*50e-6
            v['pi_plate']=phase_stats(volts(plate))
            v['grid_cathode']=phase_stats(gk)
            v['positive_grid_duty_pct']=float(np.mean(gk>0)*100)
            v['grid_mA']=float(ig.mean()*1000)
            v['cathode_mA']=float(volts(cathode_sense[0 if side=='a' else 1]).mean()*1000)
            v['kcl_error_mA']=v['cathode_mA']-v['grid_mA']-v['screen_mA']-v['plate_mA']
            v['screen_resistor_W']=float(np.mean((volts('screen_limited')-volts('el34_s'+side))**2)/screen_resistance)
    sp.cmd('destroy all')
    return dict(case=case,coefficient=coefficient,deck_sha256=digest,simulation=result)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic');parser.add_argument('diode')
    args=parser.parse_args()
    with TemporaryDirectory() as temp:
        xml=str(Path(temp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs=[]
        for case,line,drive in [('low_25W',.9,8.257),('nom_idle',1.,0),('high_idle',1.1,0),
                               ('high_18mV',1.1,18),('high_200mV',1.1,200)]:
            for gain in (0,.1):
                jobs.append(((args.sic,args.diode),xml,case,line,drive,gain,128))
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(run,jobs))
    output=dict(checkpoint='CB-223',rows=rows,screen_ceiling_V=375,max_bias_correction_V=10,
                hardware_validated=False)
    (amp.AMP/'simulation/screen-tracking-bias.json').write_text(json.dumps(output,indent=1)+'\n')
