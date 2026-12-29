"""Route the In3 trace through the bisector of the narrow passage. Keep the Power R17 footprint in place."""
from pathlib import Path
import sys,math
from contextlib import contextmanager
from unittest.mock import patch
import disk
from disk import base,m,p,f
NET='B_EARLY'
A=(8.10,58.98)
B=(21.75,61.75)
WIDTH=.40
ENDS=((14.385,58.00),(13.40,62.85))
RUNS=base.RUNS[:4]+base.RUNS[5:]


def line():
    first,last=ENDS
    chain=[(21.75,9.25),(first[0],31.-first[0]),first,last,(last[0],66.20),(16.24,69.04),(16.24,m.Y)]
    items=[]
    for i,(a,b) in enumerate(zip(chain,chain[1:])):
        w=WIDTH if i==2 else .50
        dx,dy=(abs(x-y)for x,y in zip(a,b))
        assert dy>0 and (i==2 or dx==0. or abs(dx-dy)<.000001)
        uid=f.uid(repr((NET,'In3.Cu',a,b)))
        items.append(f'(segment (start {a[0]:g} {a[1]:g}) (end {b[0]:g} {b[1]:g}) (width {w:g}) '
            f'(layer "In3.Cu") (net "{NET}") (uuid "{uid}"))')
    return '\n\t'.join(items)


def copper(source):
    board=base.copper(source)
    ix=board.index('\n\t(segment')
    return board[:ix]+'\n\t'+line()+board[ix:]


def factory():
    return {**disk.factory(),Path(__file__).name:p.sha(Path(__file__))}


@contextmanager
def drawing():
    with disk.drawing(),patch.multiple(m,RUNS=RUNS,copper=copper,dependencies=factory):
        yield


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1]).resolve()
    with drawing():
        m.build(root)
    print('channel.py',ENDS,WIDTH,(math.dist(A,B)-2-WIDTH)/2)
