"""Restore the HD preamp feed and split reference in the mains-coupled amplifier."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess

from check_heater_references import amp,probe


def transform(deck,split):
    if split:
        # Replace the original R35 10 k feed. Current for the ideal series stage
        # and the preamp reference must still flow through the transformer.
        changes={'R35 b_screen b_pre 10k':'R35 b_screen pre_feed 680\nBseries pre_feed b_pre V=3+max(0,V(pre_feed)-270.11)',
                 'R506 b_screen href 220k':'R506 b_pre href 39k\nCt_ref b_pre href 100n',
                 'R507 href 0 39k':'R507 href 0 39k',
                 'C505 href 0 47u':'C505 href 0 100n'}
        for old,new in changes.items():
            assert deck.count(old+'\n')==1,old
            deck=deck.replace(old+'\n',new+'\n')
    return deck.replace('\n.end\n','\n.options method=gear maxord=2 reltol=.0005 gmin=1e-10 rshunt=1e12 cshunt=1e-14\n.end\n')


def test(job):
    args,split,steps=job
    row=probe(args,transform=lambda deck:transform(deck,split),steps=steps)
    if split and 'nodes' in row:
        # The HREF probe now observes the actual 39k/39k branch with both caps.
        row['split_worst_hk_V']={tube:(v['grounded_ct_max_hk_V'] if tube in ('k_a','k_b')
                                      else v['native_max_hk_V']) for tube,v in row['nodes'].items()}
    return {**row,'split':split,'max_steps_per_cycle':steps}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic');parser.add_argument('diode')
    args=parser.parse_args()
    cases=[('low_clean',1,.9,12.85,True,144),('high_idle',0,1.1,0,True,144),
           ('high_clean',1,1.1,200,True,144),('high_dirty_20mV',2,1.1,20,True,144),
           ('high_dirty_200mV',2,1.1,200,True,192),('nom_dirty',2,1.,.63,True,144),
           ('native_20mV_control',2,1.1,20,False,192),('native_200mV_retry',2,1.1,200,False,256)]
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs=[(((args.sic,args.diode),xml,case,index,line,drive),split,steps)
              for case,index,line,drive,split,steps in cases]
        with ProcessPoolExecutor(max_workers=3) as pool:
            rows=list(pool.map(test,jobs))
    (amp.AMP/'simulation/split-heater-envelope.json').write_text(json.dumps(dict(checkpoint='CB-231',
        rows=rows,source_model='equivalent original total heater load; independent heater reference potentials',
        series_stage_model='ideal 267.11 V ceiling and 3 V dropout behind 680 ohms',hardware_verified=False),indent=1)+'\n')
