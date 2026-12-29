"""Store small read-only geometry records. Never call a solver or a native editor."""
import json
import re
import sys
from pathlib import Path
from importlib.metadata import version
import panel as p
import front
import overlap
import distances
from shapely.geometry import Polygon
import loopviz
from loopviz.io.kicad.sexpr import parse,child
import slot_plan as sl

STEPS={'parent':p.SOURCE,'first':p.TARGET,'guard':p.GUARD}


def readable(o):
    if isinstance(o,dict):return {k:readable(v)for k,v in o.items()}
    if isinstance(o,(list,tuple)):return [readable(v)for v in o]
    if isinstance(o,float):return round(o,8)
    return o


def route(path,cut):
    # Read the actual Edge.Cuts. The polygon from the parser can include internal cutouts.
    raw=path.read_text()
    items=[]
    for record in re.findall(r'\n\t\(gr_(?:line|arc)\b.+?\n\t\)',raw,re.S):
        q=parse(record)
        if child(q,'layer')[1]!='Edge.Cuts':continue
        xy=lambda t:tuple(map(float,child(q,t)[1:]))
        xyvals=tuple(xy(n)for n in (('start','end') if q[0]=='gr_line'else('start','mid','end')))
        items.append(min(xyvals,xyvals[::-1]))
    if cut:
        y,r=sl.SLOT_Y,sl.RADIUS
        for left,right in sl.SLOTS:
            for x,sign in [(left,-1),(right,1)]:
                items.remove(((x,round(y-r,4)),(round(x+sign*r,4),y),(x,round(y+r,4))))
            for v in (y-r,y+r):
                items.remove(((left,round(v,4)),(right,round(v,4))))
    assert len(items)==10
    return sorted(items)


def versions():
    base=Path(loopviz.__file__).parent
    return dict(shapely=version('shapely'),loopviz_files={
        k:p.sha(base/k)for k in ('io/kicad/loader.py','io/kicad/sexpr.py','geometry/shapes.py')})


def report(name):
    path=STEPS[name]
    cut=name=='guard'
    outline=route(path,cut)
    b,classes,objects,counts=p.panel(path)
    perimeter=Polygon(b.edge.exterior).boundary
    perimeter_length=sum(((x-u)**2+(y-v)**2)**.5 for (x,y),(u,v)in outline)
    assert abs(perimeter.length-perimeter_length)<1.e-6
    pin_rows=[]
    for q in b.pads():
        if q.ref in p.REFS:
            pin_rows.append(dict(part=q.id,net=p.canonical(q.net),x=q.x,y=q.y,
                          pad=q.size,bore=q.drill))
    data=dict(stage=name,pcb=p.sha(path),rules=p.sha(path.with_suffix('.kicad_dru')),
        project=p.sha(path.with_suffix('.kicad_pro')),spacing=p.sha(p.R/'rules/spacing.py'),
        outline=outline,copper_counts=counts,terminals=sorted(pin_rows,key=lambda q:q['part']),
        stack=dict(foil=[s.thickness_mm for s in b.stackup.copper],
                   dielectric=[s.thickness_mm for s in b.stackup.dielectrics]),
        source=versions(),mounts=distances.mounts(b,objects,classes),
        rule_gaps=distances.spacing(objects,classes,perimeter,cut),
        slots=distances.grooves(objects)if cut else [],
        overlap=overlap.faces(b,objects),front=front.report(path),
        release=False,hardware_verified=False,operation_authorized=False)
    return readable(data)


def run(names,write=False):
    for k in names:
        assert k in STEPS
        doc=report(k)
        path=p.D/(k+'.json')
        if write:path.write_text(json.dumps(doc,indent=1,ensure_ascii=False,allow_nan=False)+'\n')
        assert doc==json.loads(path.read_bytes())
        rows=doc['rule_gaps']['flat_challenges']
        print('measure.py',k,doc['pcb'][:12],len(rows),'challenges,',
              sum(x['reserve_mm']<0 for x in rows),'below the surface target',flush=True)


if __name__=='__main__':
    names=[v for v in sys.argv[1:] if v!='--write']
    run(names or ['parent','guard'],'--write' in sys.argv)
