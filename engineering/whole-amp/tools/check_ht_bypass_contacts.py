"""Check the 12 V Pickering 67-1-A-12/4D trial and single first/second contact faults."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from check_ht_precharge import AMP, simulate
from check_screen_start_clamp import SHA, read_model

SIM=AMP/'simulation'


def run(job):
    resistances, name, load, nominal, phase, mode, model = job
    # Use maximum initial contact resistance for all three reeds.
    stages=list(zip((1.006,2.006),resistances))
    welded=None
    if mode.startswith('open'):
        del stages[int(mode[-1])-1]
    elif mode.startswith('weld'):
        welded=int(mode[-1])-1
    start=0. if load is None else 3.
    restart=None if load is None else dict(lost_s=2.,restore_s=start,load_ohm=load)
    result=simulate((nominal,phase,680.,3.006,'timed'),end=start+3.4,bank_factor=1.2,film_factor=1.1,
                    restart=restart,stages=stages,guard_model=model,contact_ohm=.5,welded_stage=welded,
                    contact_duty=mode=='healthy')
    return dict(profile=name,mode=mode,**result)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    model=read_model(parser.parse_args().model)
    selected=json.loads((SIM/'ht-restart-margin.json').read_text())['selected_parallel_ohm']
    loads=json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']
    profiles={'cold_unloaded':None,**loads}
    jobs=[(selected,name,load,m,p,mode,model) for name,load in profiles.items()
          for m,p,mode in product((120,220),(0,90),('healthy','open1','open2','weld1','weld2'))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(run,jobs))
    (SIM/'ht-bypass-contacts.json').write_text(json.dumps(dict(checkpoint='CB-267',model_sha256=SHA,
        contact='67-1-A-12/4D',contact_ohm=.5,operate_delay_s=.006,switched_W=200,switch_A=3,
        source='https://www.pickeringrelay.com/pdfs/67-68-high-voltage-reed-relays.pdf',
        note='Single closure at 6 ms. Bounce, release delay, arcing and magnetizing inrush omitted.',
        results=results,hardware_verified=False),indent=1)+'\n')
