"""Keep an extra edge margin after the two internal slots are routed. Test in an external project first."""
import json,sys
from pathlib import Path
from unittest.mock import patch
from contextlib import contextmanager
import mount as m
from mount import p,f
SITES=(*m.SITES[:2],(27.67,16.24))
SLOTS=((10.8,34.55),(40.15,53.))
CUT=72.95
HOLE=(3.70,71.90)
WIDTH=1.30
KEEP=1.40
RUNS=list(m.RUNS)
RUNS[4]=('B_EARLY','In3.Cu',.50,[(21.75,9.25),(13.925,17.075),(13.925,66.20),(16.24,68.515),(16.24,m.Y)])
RUNS[5]=('HREF','In5.Cu',.80,[(32.875,77.375),(33.575,77.375),(37.7,73.25)]+m.RUNS[5][-1][2:])
RUNS[7]=(f.MID[1],'F.Cu',.5,[(30.14,m.Y),(27.67,m.Y)])
PRIOR=m.dependencies
BASE=m.copper
MILL=m.mill


def relief():
    for layer in ('In1.Cu','In6.Cu'):
        for i,(left,right)in enumerate(SLOTS,1):
            radius=KEEP+WIDTH/2
            a,b=left-radius,right+radius
            c,d=CUT-radius,CUT+radius
            pts=' '.join(f'(xy {x:g} {y:g})' for x,y in [(a,c),(a,d),(b,d),(b,c)])
            name=f'C12 slot {i} relief {layer}'
            yield (f'(zone (layer "{layer}") (uuid "{f.uid(name)}") (name "{name}") (hatch edge 0.5) '
                '(connect_pads (clearance 0)) (min_thickness 0.25) '
                '(keepout (tracks allowed) (vias allowed) (pads allowed) (copperpour not_allowed) (footprints allowed)) '
                '(placement (enabled no) (sheetname "")) (fill (thermal_gap 0.5) (thermal_bridge_width 0.5) '
                f'(island_removal_mode 0)) (polygon (pts {pts})))')


def mill():
    assert WIDTH==1.30
    s=MILL()
    for x in (72.05,72.70,73.35):
        assert f' {x:g})' in s
        s=s.replace(f' {x:g})',f' {x+CUT-72.70:g})')
    return s


def copper(text):
    b=BASE(text)
    h=f'(at {HOLE[0]:g} {HOLE[1]:g})'
    b=p.one(b,'(at 3.7 71.65)',h)
    ix=b.index('\n\t(zone')
    return b[:ix]+'\n\t'+'\n\t'.join(relief())+b[ix:]


def factory():
    return {**PRIOR(),Path(__file__).name:p.sha(Path(__file__))}


@contextmanager
def drawing():
    with patch.multiple(m,SITES=SITES,SLOTS=SLOTS,RUNS=RUNS,copper=copper,mill=mill,dependencies=factory):
        yield


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1]).resolve()
    with drawing():
        m.build(root)
    print('relief.py',HOLE,SLOTS,CUT,KEEP)
