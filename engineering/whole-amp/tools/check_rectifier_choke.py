"""Measure whether a small input choke reduces normal overdrive winding current."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_combined_amp_heaters import amp, trial

CHOKES={'159ZC':(.060,.7),'159ZA':(.300,6.)}


def test(job):
    base,bav,nominal,part,scale=job
    inductance, copper=CHOKES[part]
    def insert(deck):
        for ref,anode in [('D4','da'),('D6','db')]:
            old=f'{ref} {anode} b_main hvrect'
            assert deck.count(old)==1
            deck=deck.replace(old,old.replace('b_main','rect_out'))
        branch=(f'Cfilm rect_out 0 .22u\nRdc rect_out ltop {copper*1.2358}\n'
                f'Linput ltop b_main {inductance*scale}\n')
        return deck.replace('.end\n',branch+'.end\n')
    row=trial((base,bav,nominal,2.4),add_network=insert)
    return dict(part=part,L_scale=scale,**row)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav'):
        parser.add_argument(name)
    args=parser.parse_args()
    matched=json.loads((amp.AMP/'simulation/combined-rated-power.json').read_text())['groups']
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs=[]
        for part in CHOKES:
            cases=[(g['nominal_V'],.9,g['rows'][-1]['simulation']['pickup_mVpk'],1.) for g in matched]
            cases.extend([(120,1.1,100.,.85),(220,1.1,1000.,.85)])
            for mains,line,mv,scale in cases:
                base=((args.sic,args.diode),xml,f'{part}_{mains}_{mv:.2f}',line,mv,0,128)
                jobs.append((base,args.bav,mains,part,scale))
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(test,jobs))
    (amp.AMP/'simulation/rectifier-choke.json').write_text(json.dumps(dict(checkpoint='CB-254',
         input_film_uF=.22,hot_copper_multiplier=1.2358,chokes=CHOKES,rows=rows,hardware_verified=False),indent=1)+'\n')
