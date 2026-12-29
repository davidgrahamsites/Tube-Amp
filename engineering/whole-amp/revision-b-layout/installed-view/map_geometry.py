"""Read actual board outlines, tracks, pads and KiCad zone fills. The net tie is explicit."""
from display_set import *
from unittest.mock import patch
import tie


def polygon(a):
    def ring(r):return [[round(x,5),round(y,5)]for x,y in r.coords]
    if a.is_empty:return []
    if a.geom_type=='Polygon':return [ring(a.exterior),*map(ring,a.interiors)]
    return [p for child in a.geoms for p in polygon(child)]


def layout(k,path,g,rows):
    b=basis.power.load_board(path)
    assert not b.arcs and not b.warnings and not b.stackup.defaults_used
    doc=read(g)
    src=sha(path)
    assert doc['pcb_hash']==src
    layers=doc['layers']
    assert len(layers)=={'main':6,'power':8,'reverb':4}[k]
    zones=[[zone.net,layers.index(layer),polygon(shape)]for zone in b.zones
        for layer,shape in zone.fills.items()if not shape.is_empty]
    if k=='reverb':
        with patch.object(tie,'pcb',lambda tag:path):zones.append(['NT630',0,polygon(tie.strip(b).geom)])
    parts={}
    pins={}
    for ref,item in doc['parts'].items():
        fp=b.footprint(ref)
        shapes=[]
        for p in fp.pads:
            if p.layers or p.kind=='np_thru_hole':
                mask=sum(1<<layers.index(s)for s in p.layers)
                shapes.append([p.number,p.net,p.x,p.y,mask,p.drill,polygon(p.geom)])
        parts[ref]=dict(box=item['box'],sheet=' '.join(item['sheet'].split()),pads=item['pads'],
            shapes=shapes,value=fp.value)
        for pin,net,*_ in item['pads']:
            if pin and net:pins.setdefault(net,set()).add(ref+'.'+pin)
    assert {v['probe']['net']for v in rows.values()}==set(pins)
    tracks=[[t.net,layers.index(t.layer),*t.start,*t.end,t.width]for t in b.tracks]
    assert all(v.layers==layers for v in b.vias)
    vias=[[v.net,v.x,v.y,v.diameter,v.drill]for v in b.vias]
    return dict(name=NAMES[k],hash=src,layers=layers,extent=list(b.edge.bounds),rings=polygon(b.edge),
        parts=parts,zones=zones,tracks=tracks,vias=vias,pins={key:sorted(v)for key,v in pins.items()})
