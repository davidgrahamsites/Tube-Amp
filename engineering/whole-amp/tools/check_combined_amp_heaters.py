"""Couple the CB-233 output stage, split heater references and CB-241 winding feed."""
import argparse
import json
import math
import re
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from check_cathode_current_limit import amp, simulate
from check_five_volt_heater_feed import add_heater_feed
from check_heater_references import PREAMP
from check_split_heater_envelope import transform


def trial(job, *, branch_fault=None, add_network=None, trace_probe=None, extra_observations=(), screen_resistance=2200):
    base,bav,nominal,end = job
    level = base[4]
    def add(deck):
        deck = transform(deck,True)
        for node, potential in [('b_pre',267.11),('b_early',237.11),('href',133.555)]:
            deck,count = re.subn(rf'(?i)(?<=v\({node}\)=)[^ \n]+',str(potential),deck)
            assert count == 1
        hot = 1+.00393*60
        # CB-241 minimum-voltage combination. The high-line runs retain this
        # component set; they are not a low-impedance charge-current bound.
        nvt = 1.05*8.617333262e-5*300.15
        rs = (.14-nvt*math.log(2))/10
        v5 = .70-nvt*math.log(2)-5*rs
        deck, feed = add_heater_feed(deck,nominal,True,hot,bank_F=.033,fast_rectifier=(v5,.70),
                                     leakage_A=.00035+.00217,series_ohm=.033)
        resistance = feed['winding_hot_ohm']+.033
        probes = [f'Bfive_rms five_i2 0 V=(V(fwire,fac)/{resistance})^2']
        for node in PREAMP:
            probes.append(f'Bhk_{node} hk_{node} 0 V=abs(V({node},href))+6.3')
        for side in 'ab':
            probes.append(f'Bhk_out_{side} hk_out_{side} 0 V=abs(V(k_{side}))+abs(V(heater))/2')
        if level:
            source = f'VSOURCE PICKUP 0 DC 0 AC 1 SIN(0 {level/1000} 1000)'
            assert deck.count(source+'\n') == 1,source
            deck = deck.replace(source,f'Bsource PICKUP 0 V={level/1000}*min(1,max(0,(time-.04)/.1))*sin(6283.185307179586*time)')
        deck = deck.replace('.end\n','\n'.join(probes)+'\n.end\n')
        return add_network(deck) if add_network else deck
    observations = ('raw5','five_i2','hk_out_a','hk_out_b')+tuple('hk_'+n for n in PREAMP)+tuple(extra_observations)
    row = simulate((base,bav,1.5,.125,True),nominal_mains=nominal,duration=end,
                   external_network=add,observations=observations,branch_fault=branch_fault,trace_probe=trace_probe,
                   screen_resistance=screen_resistance)
    return row


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav'):
        parser.add_argument(name)
    args = parser.parse_args()
    cases = [('low_US_same_input',120,.9,8.592),('low_220_same_input',220,.9,8.630),
             ('low_220_10mV',220,.9,10.),('high_idle',220,1.1,0),
             ('high_100mV',120,1.1,100.)]
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs = [(((args.sic,args.diode),xml,name,line,drive,0,128),args.bav,mains,4.8)
                for name,mains,line,drive in cases]
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(trial,jobs))
    dest = amp.AMP/'simulation/combined-amp-heaters.json'
    dest.write_text(json.dumps(dict(checkpoint='CB-242',rows=rows,hardware_verified=False),indent=1)+'\n')
