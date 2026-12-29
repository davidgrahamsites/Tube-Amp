"""Find discharge return paths inside each local filled plane. No GND resistance solve."""
from shapely import Point,box,union_all
from opens import GND


def islands(g):
    if g.geom_type=='Polygon':
        if not g.is_empty:yield g
    elif hasattr(g,'geoms'):
        for s in g.geoms:yield from islands(s)


def check(b):
    pads={p.id:p for p in b.pads()if p.id in GND}
    assert len(pads)==4
    region=box(174,56,236,108)
    taps={k:Point(v.x,v.y)for k,v in pads.items()}
    unused=[p.geom for p in b.pads()if p.id not in pads and p.kind=='thru_hole'and p.geom.intersects(region)]
    unused+= [v.geom for v in b.vias if v.geom.intersects(region)]
    excluded=union_all(unused)
    # Keep all unrelated lands out of the proof. Use the nominal hole plus a small polygon allowance.
    bores={k:taps[k].buffer(p.drill/2+.003,quad_segs=64)for k,p in pads.items()}
    copper={layer:shape for z in b.zones if z.net=='GND'for layer,shape in z.fills.items()}
    result={}
    for layer in ('In1.Cu','In6.Cu'):
        foil=copper[layer].intersection(region).difference(excluded)
        tests={}
        for first,last in [('C29.2','R502.2'),('C30.2','R549.2'),('C29.2','R549.2'),('C30.2','R502.2')]:
            endpoints=[first,last]
            avoid=union_all([p.geom for k,p in pads.items()if k not in endpoints])
            annuli=[pads[k].geom.difference(bores[k])for k in endpoints]
            metal=union_all([foil]+annuli).difference(union_all([avoid]+list(bores.values())))
            endpoint_widths={}
            for width in [.1,.3,.35,.4]:
                core=metal.buffer(-width/2,quad_segs=16)
                possible=any(all(g.intersection(r).area>1e-5 for r in annuli)for g in islands(core))
                endpoint_widths[str(width)]=bool(possible)
            tests[first+' to '+last]=endpoint_widths
        result[layer]=dict(area_mm2=copper[layer].area,witness=tests)
    return dict(scope_mm=list(region.bounds),local=result)
