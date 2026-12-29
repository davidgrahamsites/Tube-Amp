"""Test the actual BAV199 model at the mixer/phase-inverter boundary."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import re
import subprocess
import sys

from check_screen_tracking_bias import amp,run
sys.path.insert(0,str(amp.AMP/'three-board-layout/tools'))
from check_pa_input_clamps import BAV199_SHA, vendor_model

DIVIDERS={'light':(12000,6800),'stiff':(3000,1690)}


def network(net,model,top,bottom):
    for node,rail in [('pos15',15),('neg15',-15)]:
        assert re.search(rf'(?im)^V\S+ {node} 0 {rail}$',net)
    assert 'di_bav199' not in net.lower()
    assert net.count('\n.end\n') == 1
    return net.replace('.end\n',f"""Rpos_up pos15 upper {top}
Rpos_dn upper 0 {bottom}
Rneg_up neg15 lower {top}
Rneg_dn lower 0 {bottom}
Dlim_high mix_out upper DI_BAV199
Dlim_low lower mix_out DI_BAV199
{model}
.end
""")


def test(job):
    base,bav,kind=job
    model=vendor_model(Path(bav),BAV199_SHA,'DI_BAV199')
    def insert(deck):
        return network(deck,model,*DIVIDERS[kind])
    try:
        row=run(base,add_network=insert,extra_nodes=('upper','lower'),duration=2.4)
    except (AssertionError,ValueError) as error:
        return dict(case=base[2],divider=kind,status='unresolved',reason=str(error)[-650:])
    row['divider']=kind
    return row


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav'):
        parser.add_argument(name)
    args=parser.parse_args()
    jobs=[]
    with TemporaryDirectory() as temp:
        xml=str(Path(temp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        for case,line,drive in [('low_25W',.9,8.26),('nominal_9mV',1.,9),('high_18mV',1.1,18),
                                ('high_200mV',1.1,200),('high_1V',1.1,1000)]:
            for kind in DIVIDERS:
                base=( (args.sic,args.diode),xml,case,line,drive,.1,144)
                jobs.append((base,args.bav,kind))
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(test,jobs))
    receipt=dict(checkpoint='CB-224',dividers_ohm=DIVIDERS,bav199_sha256=BAV199_SHA,rows=rows,
                 hardware_validated=False)
    (amp.AMP/'simulation/mixer-limiter.json').write_text(json.dumps(receipt,indent=1)+'\n')
