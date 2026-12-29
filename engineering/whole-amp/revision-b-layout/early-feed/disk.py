"""Pull back internal ground copper around the two mounts and the extended C12 path."""
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
from math import cos,sin,pi
import sys
import relief as base
from relief import f,p,m,SITES
SITES_FIXED={'H1':(4.99873,5.,0.,3.76),'H4':(*base.HOLE,0.,3.76),
    'R17.1':(6.9,57.78,1.2,5.82),'R17.2':(6.9,17.78,0.,1.2+5.82)}
FIRST=base.relief


def polygons():
    data={**SITES_FIXED}
    for ref,pair in zip(f.REFS,SITES,strict=True):
        data.update({f'{ref}.{i+1}':(x,m.Y,0.,.90+5.82) for i,x in enumerate(pair)})
    for part,(x,y,side,r) in data.items():
        assert r*cos(pi/64)>(3.70 if part[0]=='H'else r-.02)
        pts=[]
        for i in range(4):
            for j in range(17 if side else 16):
                a=(16*i+j)*pi/32
                u=x+(1 if i in (0,3) else -1)*side+r*cos(a)
                v=y+(1 if i<2 else -1)*side+r*sin(a)
                pts.append(f'(xy {u:.6f} {v:.6f})')
        yield part,' '.join(pts)


def relief():
    yield from FIRST()
    for layer in ('In1.Cu','In6.Cu'):
        for part,pts in polygons():
            name=f'C12 return clearance {part} {layer}'
            yield (f'(zone (layer "{layer}") (uuid "{f.uid(name)}") (name "{name}") (hatch edge 0.5) '
                '(connect_pads (clearance 0)) (min_thickness 0.25) '
                '(keepout (tracks allowed) (vias allowed) (pads allowed) (copperpour not_allowed) (footprints allowed)) '
                '(placement (enabled no) (sheetname "")) (fill (thermal_gap 0.5) (thermal_bridge_width 0.5) '
                f'(island_removal_mode 0)) (polygon (pts {pts})))')


def factory():
    return {**base.factory(),Path(__file__).name:p.sha(Path(__file__))}


@contextmanager
def drawing():
    with base.drawing(),patch.object(base,'relief',relief),patch.object(m,'dependencies',factory):
        yield


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1]).resolve()
    with drawing():
        m.build(root)
    print('disk.py',list(k for k,_ in polygons()),len(tuple(relief())))
