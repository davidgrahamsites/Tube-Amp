"""CB-033. Apply the manufacturer's B340LA input rectifier model to CB-032."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from charger_loss import run, gain, DIODE_SHA

BLOCKER_SHA = '47cf460387bd0de77ba22f0bcc316feda827427c35bc142a570e981dcefca4ee'
BLOCKER_SOURCE = 'https://www.diodes.com/spice/download/112/B340LA.spice.txt'


def card(path, name, expected):
    content=Path(path).read_bytes()
    assert sha256(content).hexdigest()==expected
    return '.MODEL '+name+content.decode().split('.MODEL '+name,1)[1]


def ratings(diode):
    rows=[]
    for temp, voltage in product((-25,25,85,125),(2.1,15,20)):
        sp=gain.sp
        sp.cmd('destroy all')
        sp.load(f"Input diode reverse check\nVtest k 0 {voltage}\nDtest 0 k DI_B340LA\n{diode}\n.temp {temp}\n.end")
        sp.cmd('op')
        rows.append(dict(temp_C=temp,reverse_V=voltage,reverse_A=-float(sp.vector('i(vtest)')[0])))
    return rows


def main(bridge_path, blocker_path):
    bridge=card(bridge_path,'DI_US1G',DIODE_SHA)
    diode=card(blocker_path,'DI_B340LA',BLOCKER_SHA)
    rows=[run(bridge,v,t,0,1,blocker=diode,mode=mode,source_V=raw)
          for v,t,mode,raw in product((1.95,2.052,2.075),(-25,25,85,125),
                                      ('mute','play','handover'),(2.9,3.5))]
    result=dict(blocker_sha256=BLOCKER_SHA,blocker_source=BLOCKER_SOURCE,reverse_op=ratings(diode),bridge_sha256=DIODE_SHA,
                scope='Manufacturer diode card, input path 0.2 ohm, initial FULL MUTE, quiet PLAY '
                      'or quiet PLAY receiving MUTE 80 us after the input short. One uF local input. '
                      'No manufacturer regulator or converter macromodel.',rows=rows)
    (gain.MODULE/'results/passive-blocker.json').write_text(json.dumps(result,indent=1,default=float)+'\n')


if __name__=='__main__':
    main(*sys.argv[1:3])
