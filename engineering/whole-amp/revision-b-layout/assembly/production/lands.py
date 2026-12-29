"""Check board features separately from layer photographs and assembly tolerances."""
from collections import Counter
import re,json,math
import shapely as sh
from catalog import parts
from plot import BASE
from films import marks,pieces

def planar(b,source):
    outer=re.findall(r'\(layer "[FB].Cu"\s*\(type "copper"\)\s*\(thickness ([^)]+)',source.read_text())
    assert outer==['0.07','0.07']
    through=[]
    for q in b.pads():
        if q.kind!='thru_hole':continue
        assert q.drill and q.drill>0
        through.append([round((min(q.size)-q.drill)/2,6),q.ref,q.number,*q.size,q.drill])
    smd=[q for q in b.pads()if q.kind=='smd'and q.number and q.layers]
    tree=sh.STRtree([q.geom for q in smd])
    pairs=[]
    shared=[]
    for i,q in enumerate(smd):
        for j in tree.query(q.geom,predicate='dwithin',distance=2):
            a=smd[j]
            if j<=i or set(a.layers).isdisjoint(q.layers)or (a.ref==q.ref and a.number==q.number):continue
            gap=round(q.geom.distance(a.geom),6)
            row=[gap,q.ref,q.number,a.ref,a.number]
            if a.net and a.net==q.net:
                if gap<.20:shared.append(row)
            else:pairs.append(row)
    return dict(outer_mm=.07,tracks=len(b.tracks),minimum_track=min(t.width for t in b.tracks),
        pth=len(through),minimum_ring=min(through,default=None),below_0254=sorted(r for r in through if r[0]<.254),
        smd_different_net_minimum=min(pairs,default=None),smd_below_02=sorted(r for r in pairs if r[0]<.19999),
        smd_shared_below_02=sorted(shared),narrow_sections=Counter(p.ref for p in smd if min(p.size)<.24999))

def lead_shapes(d,b):
    out={}
    for ref in (['U5','U2']if d.name=='T05_Return'else ['U3','U210']if d.name.startswith('PowerControl')else []):
        group=[q for q in b.pads() if q.ref==ref and q.number and q.kind=='smd']
        def artwork(layer):return [g for c,g in pieces([(c,g)for c,g in marks(d,'F_'+layer)if c==ref])]
        copper=sh.union_all([q.geom for q in group])
        mask,paste=artwork('Mask'),artwork('Paste')
        def sizes(seq):
            return Counter(' × '.join(f'{v:.4f}'for v in sorted([m.bounds[2]-m.bounds[0],m.bounds[3]-m.bounds[1]])) for m in seq)
        def calc(seq):
            return min(g.distance(k)for i,g in enumerate(seq)for k in seq[:i])
        out[ref]=dict(mask=sizes(mask),paste=sizes(paste),distinct_pins=len({q.number for q in group}),
              closest_openings=round(calc(mask),5),closest_separate_copper=round(calc(list(sh.get_parts(copper))),5),
              paste_outside_mask=round(sh.union_all(paste).difference(sh.union_all(mask)).area,7))
        if ref=='U210':
            pad=max(mask,key=lambda g:g.area)
            win=[g for g in paste if pad.covers(g)]
            assert len(win)==6 and len(mask)==25
            out[ref]['pad25']=dict(windows=len(win),mm2=round(pad.area,6),printed_mm2=round(sum(g.area for g in win),6),
                fill=round(sum(g.area for g in win)/pad.area,6))
        if ref=='U5':
            assert len(mask)==10 and len(paste)==12 and len(group)==14
            assert all(q.geom.distance(p.geom)>0.19998 for i,q in enumerate(group) for p in group[:i] if p.number!=q.number)
    return out

def chips(b,key):
    sizes=json.loads((BASE/'drawings'/'chip_sizes.json').read_bytes())
    design=parts(key)
    holes=[(q.ref,q.geom)for q in b.pads()if re.fullmatch('H[0-9]+',q.ref)]
    heads=[(q.ref,q.geom)for q in b.pads()if q.ref.startswith('J')]
    rows=[]
    for f in b.footprints:
        part=design[f.ref]
        m=part['mpn']
        if not f.ref.startswith('C')or m not in sizes or sizes[m]['kind']!='cap':continue
        # Rank actual solder lands by the closest feature in board plan. Either side can load the board.
        lands=sh.union_all([p.geom for p in f.pads if p.kind=='smd'and p.number])
        assert not lands.is_empty
        def closest(items):
            return min(([round(lands.distance(g),4),r]for r,g in items),default=None)
        rows.append(dict(ref=f.ref,part=m,x=f.x,y=f.y,angle=f.angle,side=f.side,
                 edge=round(lands.distance(b.edge.boundary),4),mount=closest(holes),connector=closest(heads)))
    return sorted(rows,key=lambda r:r['ref'])
