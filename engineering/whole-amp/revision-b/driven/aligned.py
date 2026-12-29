"""Fix the first symmetric pulse to 50% duty. Leave all subsequent samples exactly as recorded."""
from pathlib import Path
import sys
from unittest.mock import patch
import numpy as np
import pulse as full
from pulse import source,sha,read

CODE={**full.CODE,Path(__file__).name:sha(Path(__file__))}
BASE=full.base
FIXTURE=full.fixture


def base(folder,key,khz,ns):
    p=BASE(folder,key,khz,ns)
    return p.with_name('aligned-'+p.name.removeprefix('wave-'))


def aligned(deck,t,w,khz):
    # A 1.25 µs sample precedes the rest of a 100 µs amplitude ramp at 400 kHz.
    # Do not alter the stored command. Rewrite only the virtual first sample.
    mask=t<.75e-3/khz
    assert t[mask][-1]>.5e-3/khz and t[~mask][0]<1.e-3/khz
    modified={k:v.copy() for k,v in w.items()}
    for k in ('srcp','srcn'):modified[k][mask]=7.5
    modified['signal'][mask]=0.
    d,samples,command,scale,area=FIXTURE(deck,t,modified,khz)
    actual=np.interp(samples,t,w['srcp']-w['srcn'])
    assert command[0]==0. and abs(actual[0])<.001 and np.array_equal(actual[1:],command[1:])
    print('aligned.py initial command',khz,actual[0],len(samples),flush=True)
    return d,samples,command,scale,area


def run(folder,arg,verify):
    a,b,khz,ns=arg.split(':')
    with patch.object(full,'base',base),patch.object(full,'fixture',aligned),patch.object(full,'CODE',CODE):
        full.test(folder,a+':'+b,int(khz),int(ns),verify)


if __name__=='__main__':
    for arg in sys.argv[2:]:
        if arg!='--check':run(Path(sys.argv[1]),arg,'--check'in sys.argv)
