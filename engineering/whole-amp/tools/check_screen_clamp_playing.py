"""Check the cold-start catch diode in the warm six-tube and heater circuit."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess

from check_combined_amp_heaters import amp,trial
from check_screen_start_clamp import read_model,SHA


def check(job, *, duration=2.4, screen_drop_V=0):
    base,bav,mains,model,state=job
    def attach(deck):
        if screen_drop_V:
            original = 'Bdrop B_SCREEN screen_limited V=max(0,V(B_SCREEN)-375)'
            assert deck.splitlines().count(original) == 1
            deck = deck.replace(original,
                f'Bdrop B_SCREEN screen_limited V=max(min({screen_drop_V},max(0,V(B_SCREEN))),V(B_SCREEN)-375)')
        element='Dcatch guard b_main DI_US1M' if state=='fitted' else 'Rshort guard b_main .01'
        block='Vcatch b_screen guard 0\n'+element+'\n'+model+'\n'
        return deck.replace('.end\n',block+'.end\n')
    return dict(guard=state,**trial((base,bav,mains,duration),add_network=attach))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav','catch'):
        parser.add_argument(name)
    args=parser.parse_args()
    matched=json.loads((amp.AMP/'simulation/combined-rated-power.json').read_text())['groups']
    cases=[(g['nominal_V'],.9,g['rows'][-1]['simulation']['pickup_mVpk'],state) for g in matched for state in ('fitted','short')]
    cases.extend([(220,1.1,0.,'fitted'),(120,1.1,100.,'fitted'),(120,1.1,100.,'short')])
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        model=read_model(args.catch)
        jobs=[(((args.sic,args.diode),xml,f'{mains}_{mv:.2f}_{state}',line,mv,0,128),args.bav,mains,model,state)
              for mains,line,mv,state in cases]
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(check,jobs))
    (amp.AMP/'simulation/screen-clamp-playing.json').write_text(json.dumps(dict(checkpoint='CB-262',model_sha256=SHA,
        rows=rows,hardware_verified=False),indent=1)+'\n')
