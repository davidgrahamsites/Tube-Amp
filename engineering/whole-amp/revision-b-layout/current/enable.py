"""Separate the LT3086 power input from the shutdown input. Compare the common-pad trial."""
from pathlib import Path
import numpy as np
from ports import response,E,actual,finish,read,dump,sha,pcb,version


def solve():
    tag='power'
    rev=version()
    h=read(E/'power-branches.json')['groups']['CTRL_RAW']['cell_mm']
    p=pcb(tag)
    key=sha(p)
    # The shutdown input is tied on the board. The device does not short it to its power input.
    pins=['JC021.1','JC032.1','U6.5','U6.6']
    result,mat=response(finish(actual(tag)),'CTRL_RAW',pins,h)
    full=np.array(result['terminal_ohm'])
    assert min(np.linalg.eigvalsh(full))>0
    path=E/'power-enable.npz'
    np.savez_compressed(path,CTRL_RAW=mat)
    f=Path(__file__)
    out=dict(geometry_hash=key,basis_hash=sha(path),revision=rev,reader_hash=sha(f),
        ports_hash=sha(f.with_name('ports.py')),group=result,release=False,hardware_verified=False)
    assert sha(p)==key
    dump(E/'power-enable.json',out)
    print('enable.py',result['nodes'],result['rows'],result['reciprocity_ohm'],flush=True)


if __name__=='__main__':solve()
