"""Test a bypassed cathode-current ceiling with the segmented grid-bias supply."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess

from check_bias_shunt import amp,run,network,DIVIDERS,BAV199_SHA,vendor_model,shunt


def simulate(job, *, nominal_mains=220, duration=2.4, branch_fault=None,
             external_network=None, observations=(), trace_probe=None, screen_resistance=2200):
    base,bav,drop,current,limited=job
    model=vendor_model(Path(bav),BAV199_SHA,'DI_BAV199')
    def insert(deck):
        if limited:
            deck=network(deck,model,*DIVIDERS['light'])
        deck=shunt(deck,8,6.8,(80,15))
        for ref,side in [('R110','A'),('R111','B')]:
            old=f'{ref} K_{side} 0 1.0'
            assert deck.count(old+'\n')==1
            v=f'V(K_{side},sense_{side})'
            # Piecewise operating envelope. Each regulator and setting resistor
            # together require 1.25 V plus the assumed regulator dropout at limit.
            branch=f'{current}/({drop}+1.25)*{v}'
            deck=deck.replace(old,f"""{ref} sense_{side} 0 1.0
Blimit_{side} K_{side} sense_{side} I=min({current},max(0,{branch}))
Clocal_{side} K_{side} sense_{side} 220u
Rrelease_{side} K_{side} sense_{side} 100k
Bmonitor_{side} power_{side} 0 V={v}*min({current},max(0,{branch}))
""")
        if branch_fault:
            side, state = branch_fault
            assert side in ('A', 'B') and state in ('short', 'open', 'cap_open')
            if state == 'short':
                deck = deck.replace('.end\n',f'Rfault K_{side} sense_{side} .01\n.end\n')
            elif state == 'open':
                deck = '\n'.join(row for row in deck.split('\n')
                                  if not row.startswith(f'Blimit_{side} '))
            else:
                deck = '\n'.join(row for row in deck.split('\n')
                                  if not row.startswith(f'Clocal_{side} '))
            deck = deck.replace('.end\n',f'Bterm kdiff 0 V=V(K_{side},sense_{side})\n.end\n')
        return external_network(deck) if external_network else deck
    try:
        row=run(base,add_network=insert,extra_nodes=('sense_a','sense_b','power_a','power_b','z_ma') + (('kdiff',) if branch_fault else ()) + observations,
                nominal_mains=nominal_mains,duration=duration,trace_probe=trace_probe,
                cathode_sense=('sense_a','sense_b'),screen_resistance=screen_resistance)
    except (AssertionError,ValueError) as error:
        return dict(case=base[2],mixer_limiter=limited,dropout_V=drop,limit_A=current,
                    unresolved=str(error)[-900:])
    return {**row,'mixer_limiter':limited,'dropout_V':drop,'limit_A':current}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav'):parser.add_argument(name)
    args=parser.parse_args()
    cases=[('low_9mV',.9,9,1.5,.125,True),('low_10mV',.9,10,1.5,.125,True),
           ('high_idle',1.1,0,1.5,.125,True),('high_200mV',1.1,200,1.5,.125,True),
           ('high_1V',1.1,1000,1.5,.125,True),('high_no_diode_1V',1.1,1000,1.5,.125,False),
           ('low_upper_drop',.9,9,3,.119,True),('high_high_limit',1.1,1000,3,.132,True)]
    with TemporaryDirectory() as temp:
        xml=str(Path(temp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs=[(((args.sic,args.diode),xml,name,line,drive,0,128),args.bav,drop,current,limited)
              for name,line,drive,drop,current,limited in cases]
        with ProcessPoolExecutor(max_workers=3) as pool:
            rows=list(pool.map(simulate,jobs))
    (amp.AMP/'simulation/cathode-current-limit.json').write_text(json.dumps(dict(
         checkpoint='CB-230',bypass_uF=220,device_model='piecewise static terminal characteristic',
         rows=rows,hardware_verified=False),indent=1)+'\n')
