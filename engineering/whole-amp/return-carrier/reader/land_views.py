"""Export four matching windows of the two native front layers. Keep the actual pad radii."""
from pathlib import Path
import sys
from shapely import box,Point,union_all
C=Path(__file__).resolve().parents[1]/"revision-c"
sys.path.insert(0,str(C))
import seal_c,inspect_c as scan
from lands_c import REFERENCES,B,read
OUT=C/"analysis/evidence"


def shape(g,window,color,stroke=None):
    kept=g.intersection(window)
    if kept.area<1.e-9:return ""
    if kept.geom_type!="Polygon":
        return "".join(shape(p,window,color,stroke) for p in kept.geoms)
    def path(curve):
        return "M"+" ".join(f"{x:.4f},{y:.4f}" for x,y in curve.coords[:-1])+"Z"
    d=path(kept.exterior)+"".join(path(r) for r in kept.interiors)
    style=f'stroke="{stroke}" stroke-width=".032" stroke-dasharray=".08,.05"' if stroke else ''
    return f'<path fill="{color}" fill-rule="evenodd" {style} d="{d}"/>'


def window(ref,a,b,info):
    item=lambda dev:next(x for x in dev.footprints if x.ref==ref)
    center=item(a)
    assert (center.x,center.y)==(item(b).x,item(b).y)
    x,y=center.x,center.y
    w,h=7.8,5.4
    area=box(x-w/2,y-h/2,x+w/2,y+h/2)
    labels=sorted(center.pads,key=lambda p:p.number)
    nets={p.net for p in labels}
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="780" height="540" role="img" aria-labelledby="title">',
         f'<title id="title">{ref} front copper. Orange shows the new pads. The dashed line shows the B pad edges. View width 7.8 mm.</title>',
         f'<rect width="100%" height="100%" fill="#102536"/><g transform="translate({w/2-x:.4f} {h/2-y:.4f})">']
    for high in (False,True):
        foil=union_all([g for net,g,_ in scan.foil(a) if (net in nets)==high and g.intersects(area)])
        out.append(shape(foil,area,"#398d99" if high else "#38546c"))
    for t in [*a.vias,*a.pads()]:
        if t.drill:out.append(shape(Point(t.x,t.y).buffer(t.drill/2),area,"#071420"))
    for p in labels:
        key=f"{ref}.{p.number}"
        r=info["lands"][key]
        prior=next(t for t in item(b).pads if t.number==p.number)
        assert scan.bounds(p.geom)==r["bounds_mm"] and scan.bounds(prior.geom)==r["prior_bounds_mm"]
        out.extend([shape(p.geom,area,"#ffbb72"),shape(prior.geom,area,"none","#4e290b"),
            f'<text x="{p.x:.4f}" y="{p.y+.105:.4f}" text-anchor="middle" fill="#14212b" font-family="Arial" font-size=".31" font-weight="700">{p.number}</text>'])
    out.append('</g><path d="M.32,4.92 V5.04 H1.32 V4.92" fill="none" stroke="white" stroke-width=".028"/>')
    out.append('<text x=".82" y="4.79" text-anchor="middle" font-size=".193" fill="white" font-family="Arial">1 mm</text></svg>')
    return "\n".join(out)+"\n"


if __name__=="__main__":
    assert __debug__
    seal_c.locked()
    a,b=[scan.audit.adapter.load_board(p/"board"/scan.PCB) for p in (C,B)]
    info=read(C/"evidence/geometry.json")
    for ref in REFERENCES:
        result=window(ref,a,b,info)
        target=OUT/(ref+"-lands.svg")
        if "--check" in sys.argv:assert result==target.read_text()
        else:target.write_text(result)
    print("land_views.py",len(REFERENCES),"windows, 7.8 x 5.4 mm each")
