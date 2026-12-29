"""Check nominal and hypothetical offsets in mm. Ignore no local fixed copper."""
from itertools import combinations
from shapely.geometry import box, Polygon
from shapely import STRtree
import variant as v
from variant import p, slot_plan


def brief(f):
    return f'{f.net} {f.where}'


def minimum(rows):
    return min(rows,key=lambda z:z['gap'])


def pair_inventory(classes,parts,plan,contract=0.,combined=0.,details=False):
    # Count once per physical pair on a common foil. New offsets affect only this window.
    assert 0. <= contract < plan.width/2 and 0. <= combined <= .50
    shorter=[(a+contract,b-contract)for a,b in plan.slot_x]
    tree=STRtree([q.outline for q in parts])
    faces={'F.Cu','B.Cu'}
    active=set()
    for k,q in enumerate(parts):
        if q.net in p.KEYS and q.core.intersects(box(0,0,85,82)):
            active.add(k)
    table=[]
    gaps=[]
    surface=[]
    cuts=[]
    count=0
    for k in sorted(active):
        a=parts[k]
        for i in sorted(tree.query(a.outline,predicate='dwithin',distance=12.)):
            b=parts[i]
            if (i in active and i<=k) or b.kind=='fill' or a.net==b.net:continue
            planes=set(a.layers).intersection(b.layers)
            if not planes:continue
            count+=1
            rule=p.spacing.pair(classes[a.net],classes.get(b.net,'process'))
            d=a.distance(b)-combined
            info=dict(a=brief(a),b=brief(b),mm=d,layers=sorted(planes))
            gaps.append(dict(info,need=rule['air_mm'],gap=d-rule['air_mm']))
            if details:
                table.append(dict(first=brief(a),second=brief(b),common_layers=' '.join(sorted(planes)),
                      gap_mm=round(d,8),air_mm=rule['air_mm'],spare_mm=round(d-rule['air_mm'],8),
                      surface_mm=None,path_bound_mm=None,cross_x_mm=None))
            if not faces.intersection(planes):continue
            need=rule['surface_mm']
            path,x=(d,None)
            if d+1e-8<need:
                path,x=slot_plan.projection(a,b,shorter,plan.y)
                path-=combined
                cuts.append(dict(info,need=need,bound=path,crossing=x,gap=path-need))
            if details:
                table[-1].update(surface_mm=need,path_bound_mm=round(path,8),
                    cross_x_mm=(round(x,8)if x is not None else None))
            surface.append(dict(info,need=need,bound=path,crossing=x,gap=path-need))
    if details:return sorted(table,key=lambda t:(t['spare_mm'],t['first'],t['second']))
    return dict(pairs=count,air=minimum(gaps),surface=minimum(surface),
        shortest_air_at_cut=min(cuts,key=lambda x:x['mm']),
        count_at_cut=len(cuts),worst_at_cut=minimum(cuts),
        below_air=[q for q in gaps if q['gap'] < -1.e-8],
        below_surface=[q for q in surface if q['gap'] < -1.e-8])


def slots(parts,plan):
    def smallest(center,group):
        return minimum(dict(gap=center.distance(q.core)-plan.width/2-q.radius,
                item=brief(q),layer=q.layers[0])for q in parts if q.layers and q.kind in group)
    return [dict(land=smallest(s,('pad','via')),line=smallest(s,('track',)),
                 fill=smallest(s,('fill',)),
                 gnd_track=minimum(dict(gap=s.distance(q.core)-plan.width/2-q.radius,
                     item=brief(q))for q in parts if q.kind=='track'and q.net=='GND'))
            for s in v.slots(plan)]


def mounts(board,classes,parts,front,plan):
    hot={'plates','elevation','mid','bulk','red'}
    fixed=[q for q in parts if q.kind!='fill' and q.layers]
    exposed=[q for q in fixed if set(q.layers)&{'F.Cu','B.Cu'}]
    perimeter=Polygon(board.edge.exterior).boundary
    rows={}
    for ref in ('H1','H4'):
        c,r=front[ref]['yard']
        assert r==3.45
        def best(data):
            return minimum(dict(gap=c.distance(q.core)-q.radius-r,item=brief(q))for q in data)
        high=best(q for q in exposed if classes.get(q.net)in hot)
        rows[ref]=dict(x=c.x,y=c.y,metal=high,bore=high['gap']+r-1.6,
           disk_to_edge=perimeter.distance(c)-r,
           disk_to_cut=min(s.distance(c)-r-plan.width/2 for s in v.slots(plan)),
           disk_to_exposed=best(exposed),disk_to_fixed=best(fixed),
           bore_to_fill=min(c.distance(q.core)-1.6 for q in parts if q.kind=='fill'))
    return rows


def place(front,plan):
    results={}
    for ref in (*p.REFS,'H1','H4'):
        q=front[ref]
        result={}
        for k in ('yard','body'):
            if k not in q:continue
            shape,r=q[k]
            result[k]=minimum(dict(gap=shape.distance(a[k][0])-r-a[k][1],item=name)
                              for name,a in front.items()if name!=ref and k in a)
            result[k+'_to_cut']=min(shape.distance(s)-r-plan.width/2 for s in v.slots(plan))
        results[ref]=result
    return results


def leads(parts,front,limits):
    # Use straight horizontal conductors from outer pin edge to the body face.
    # Both body lengths place the body at the midpoint of the two terminals.
    pads=v.pads(parts)
    exposed=[q for q in parts if 'F.Cu' in q.layers]
    wire=limits['spec']['lead_mm'][1]/2
    minimum_body=limits['spec']['length_mm'][0]
    wires={}
    reach=[]
    for ref in p.REFS[1:]:
        plus,minus=[pads[ref+suffix] for suffix in ('.1','.2')]
        center=(plus.core.x+minus.core.x)/2
        h=plus.core.y
        assert h==minus.core.y
        reach.append(dict(item=ref,room=(plus.core.x-minus.core.x-
                     limits['spec']['length_mm'][1])/2))
        for q,x0,x1 in [(plus,center+minimum_body/2,plus.core.x+wire),
                        (minus,minus.core.x-wire,center-minimum_body/2)]:
            assert x1>x0
            wires[q.where]=(q.net,box(x0,h-wire,x1,h+wire))
    adjacent=minimum(dict(a=name,b=brief(b),gap=w.distance(b.core)-b.radius)
        for name,(net,w) in wires.items()for b in exposed
        if b.net!=net and b.where.split('.')[0]!=name.split('.')[0])
    mutual=minimum(dict(a=i,b=j,gap=x.distance(y))for (i,(ni,x)),(j,(nj,y))
        in combinations(wires.items(),2)if ni!=nj and i.split('.')[0]!=j.split('.')[0])
    start=front['H4']['yard'][0]
    end=front['H1']['yard'][0]
    def axial_disk(c):
        # All points on a straight vertical lead face the disk on the outer side.
        return min(c.distance(pads[f'R17.{i}'].core)for i in (1,2))-.415-3.45
    return dict(body=minimum_body,to_copper=adjacent,other_leads=mutual,
          all_lead_room=reach,lead_to_disk_H4=min(start.distance(w)-3.45 for _,w in wires.values()),
          r17_lead_H1=axial_disk(end),r17_lead_H4=axial_disk(start),
          allowance_per_end_for_5p5=(minimum_body-5.5)/2,
          deficit_at_8=8-minimum_body)


def ground(parts,plan,front):
    fills=[q for q in parts if q.kind=='fill'and q.net=='GND']
    early=[q for q in parts if q.net in p.PLATES and q.where.startswith('R552.')]
    radius=1.40+plan.width/2
    # Rectangles describe limits on plane fill only. Fixed tracks remain separate.
    return dict(keepout_rectangles=[
         [x-radius,plan.y-radius,y+radius,plan.y+radius]for x,y in plan.slot_x],
         example_gnd_pullback_to_slot=radius-plan.width/2,
         example_gnd_pullback_to_new_plates=5.75,
         example_gnd_pullback_to_H4_center=2.10,
         fill_to_pad=minimum(dict(item=brief(a),layer=b.layers[0],gap=a.distance(b))
               for a in early for b in fills),
         fill_to_bore=min(q.core.distance(front['H4']['yard'][0])-1.6 for q in fills),
         fill_to_cut=min(s.distance(q.core)-plan.width/2 for q in fills for s in v.slots(plan)))


def summarize(raw,plan,limits):
    board,classes,items,front=raw
    return dict(air_surface=pair_inventory(classes,items,plan),slots=slots(items,plan),
         mounts=mounts(board,classes,items,front,plan),placement=place(front,plan),
         leads=leads(items,front,limits),ground=ground(items,plan,front))


def analyze(raw,plan,limits):
    native,classes,parts,local=raw
    items,front=v.moved(parts,local,plan)
    return summarize((native,classes,items,front),plan,limits)
