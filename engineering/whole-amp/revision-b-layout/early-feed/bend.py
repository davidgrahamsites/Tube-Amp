"""Use the published sites and the revised slots. Center In3 and move the two limiting heater reference bends."""
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
import sys
import channel as turn
from channel import disk,base,m,p,f
Y=70.04
SITES=(base.SITES[0],(45.03,29.79),(27.57,16.14))
FEED=turn.ENDS
NODES=[(21.75,9.25),(14.385,16.615),*FEED,(13.4,66.2),(16.14,68.94),(16.14,Y)]
RUNS=[
    *base.RUNS[:2],
    ('B_PRE','In2.Cu',.50,[(60.25,9.25),(69.25,18.25),(69.25,64),(63.21,Y),(62.86,Y)]),
    ('B_PRE','In2.Cu',.50,[(62.86,Y),(62.86,73.36),(66.875,77.375)]),
    ('HREF','In5.Cu',.80,[(32.875,77.375),(33.425,77.375),(37.50,73.30),(37.50,67.45),
          (40.1,64.85),(40.1,56.65),(43.5,53.25),(66.9,53.25),(70.15,56.5),(70.15,66),
          (74.4,70.25),(82.675,70.25)]),
    (f.MID[0],'F.Cu',.5,[(47.62,Y),(45.03,Y)]),
    (f.MID[1],'F.Cu',.5,[(29.79,Y),(27.57,Y)])]
FULL=RUNS+[(turn.NET,'In3.Cu',w,NODES[i:i+2])for i,w in enumerate((.5,.5,turn.WIDTH,.5,.5,.5))]


def copper(source):
    with patch.object(m,'RUNS',RUNS):
        board=base.copper(source)
    for marker,a,b in [('end','88.125 76','88.125 75.7'),('start','88.125 76','88.125 75.7'),
                       ('end','82.375 70.25','82.675 70.25')]:
        board=p.one(board,f'({marker} {a})',f'({marker} {b})')
    items=[]
    for net,layer,w,(a,b) in FULL[len(RUNS):]:
        dx,dy=(abs(x-y)for x,y in zip(a,b))
        assert dy>0 and (w==turn.WIDTH or dx==0 or abs(dx-dy)<1.e-7)
        uid=f.uid(repr((net,layer,a,b)))
        items.append(f'(segment (start {a[0]:g} {a[1]:g}) (end {b[0]:g} {b[1]:g}) (width {w:g}) '
            f'(layer "{layer}") (net "{net}") (uuid "{uid}"))')
    ix=board.index('\n\t(segment')
    return board[:ix]+'\n\t'+'\n\t'.join(items)+board[ix:]


def factory():
    return {**turn.factory(),Path(__file__).name:p.sha(Path(__file__))}


@contextmanager
def drawing():
    with (disk.drawing(),patch.multiple(m,SITES=SITES,Y=Y,RUNS=FULL,copper=copper,dependencies=factory),
          patch.object(disk,'SITES',SITES)):
        yield


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1]).resolve()
    with drawing():
        m.build(root)
    print('bend.py',SITES,Y,FEED)
