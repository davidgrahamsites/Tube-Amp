"""Compare separate cathode feedback resistors under the CB-224 asymmetric overload."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess

from check_mixer_limiter import amp,run,network,DIVIDERS,BAV199_SHA,vendor_model


def test(job):
    base,bav,resistance,reference=job
    model=vendor_model(Path(bav),BAV199_SHA,'DI_BAV199')
    def insert(deck):
        if reference:
            return deck
        deck=network(deck,model,*DIVIDERS['light'])
        for label,side in [('R110','A'),('R111','B')]:
            old=f'{label} K_{side} 0 1.0'
            assert deck.count(old+'\n')==1
            deck=deck.replace(old,f'{label} sense_{side} 0 1.0\nRlocal_{side} K_{side} sense_{side} {resistance}\nClocal_{side} K_{side} sense_{side} 220u')
        return deck
    try:
        if reference:
            row=run(base,add_network=insert,duration=2.4,screen_resistance=4700,ceiling=1000,trim=16577.1484375)
        else:
            probes=('sense_a','sense_b')
            row=run(base,add_network=insert,extra_nodes=probes,duration=2.4,cathode_sense=probes)
    except (ValueError,AssertionError) as exc:
        return dict(case=base[2],cathode_ohm=resistance,reference=reference,unresolved=str(exc)[-900:])
    return {**row,'cathode_ohm':resistance,'reference':reference}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav'):
        parser.add_argument(name)
    args=parser.parse_args()
    jobs=[]
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        for case,line,drive in [('low_9mV',.9,9),('low_11mV',.9,11),('high_idle',1.1,0),
                               ('high_200mV',1.1,200),('high_1V',1.1,1000)]:
            for resistor in (47,100):
                base=((args.sic,args.diode),xml,case,line,drive,.1,128)
                jobs.append((base,args.bav,resistor,False))
        for level in (200,1000):
            base=((args.sic,args.diode),xml,'reference_'+str(level),1.1,level,0,128)
            jobs.append((base,args.bav,0,True))
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(test,jobs))
    (amp.AMP/'simulation/el34-cathode-feedback.json').write_text(json.dumps(dict(
        checkpoint='CB-227',bypass_uF=220,rows=rows,hardware_validated=False),indent=1)+'\n')
