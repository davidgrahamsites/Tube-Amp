"""Read actual Gerber X2 mask, legend and paste film independently of KiCad."""
import collections,math
import numpy as np
import shapely as sh
from gerbonara import GerberFile
from gerbonara.utils import approximate_arc
from gerbonara import graphic_primitives as gp
# All shapes are in Gerber coordinates. Flip Y only for the KiCad report.
def line(p):
    if isinstance(p,gp.Arc):
        pts=list(approximate_arc(p.cx,p.cy,p.x1,p.y1,p.x2,p.y2,p.clockwise,max_error=.00008))
        if (p.x1,p.y1)==(p.x2,p.y2):
            return sh.Point(p.cx,p.cy).buffer(math.dist((p.x1,p.y1),(p.cx,p.cy)),quad_segs=192).exterior
        return sh.LineString(pts)
    assert isinstance(p,gp.Line),type(p)
    return sh.LineString([(p.x1,p.y1),(p.x2,p.y2)])

def poly(p):
    assert p.polarity_dark
    if isinstance(p,gp.Circle):
        return sh.Point(p.x,p.y).buffer(p.r,quad_segs=112)
    if isinstance(p,gp.Rectangle):
        return sh.Polygon(p.to_arc_poly().outline)
    if isinstance(p,gp.ArcPoly):
        if any(a and a[0]!=None for a in p.arc_centers or []):
            p=p.approximate_arcs(.00008)
        g=sh.Polygon(p.outline)
        return g if g.is_valid else sh.make_valid(g)
    return line(p).buffer(p.width/2,quad_segs=48)
def read(d,k):
    return GerberFile.open(d/(d.name+'-'+k+'.gbr')).objects

def marks(d,k):
    for obj in read(d,k):
        geom=sh.union_all([poly(p)for p in obj.to_primitives('mm')])
        if geom.area<=0:continue
        assert geom.is_valid
        yield (obj.attrs.get('.C',('?',))[0],geom)

def tag(mark):
    a,p=mark
    x,y=p.centroid.coords[0]
    return [a,round(x,4),round(-y,4)]

def pieces(rows):
    """Rejoin compound corners. Every overlap must belong to one named component."""
    if not rows:return []
    tree=sh.STRtree([g for _,g in rows])
    result=[]
    for g in sh.get_parts(sh.union_all([g for _,g in rows])):
        refs={rows[i][0]for i in tree.query(g,predicate='intersects')}
        assert len(refs)==1 and g.geom_type=='Polygon' and g.is_valid,refs
        result.append((next(iter(refs)),g))
    return result

def webs(rows):
    bodies=[g for _,g in rows]
    tree=sh.STRtree(bodies)
    best=None
    values=[]
    for i,g in enumerate(bodies):
        for j in tree.query(g,predicate='dwithin',distance=2):
            if j<=i:continue
            other=bodies[j]
            gap=round(g.distance(other),6)
            item=[gap,tag(rows[i]),tag(rows[j])]
            if best is None or best>item:best=item
            if gap<.19999:values.append(item)
    return dict(count=len(rows),within_2=best,less_than_02=sorted(values),below_01=sum(q[0]<.09999 for q in values))

def print_check(d,side,rows):
    openings=[g for _,g in rows]
    tree=sh.STRtree(openings)
    widths=collections.Counter()
    ink=[];r=[]
    for obj in read(d,side+'_Silkscreen'):
        for p in obj.to_primitives('mm'):
            if isinstance(p,(gp.Line,gp.Arc)):
                widths[round(p.width,5)]+=1
                ink.append(line(p));r.append(p.width/2)
            else:ink.append(poly(p));r.append(0)
    hits=[]
    if ink and openings:
        ixs,ds=tree.query_nearest(ink,return_distance=True,all_matches=False)
        for (i,j),x in zip(ixs.T,ds):
            gap=round(float(x-r[i]),5)
            if gap>.8:continue
            hits.append([gap,tag(rows[j]),tag(['ink',ink[i]]),round(2*r[i],4)])
    hits.sort()
    tight=[q for q in hits if q[0]<.14999]
    return dict(objects=len(ink),widths={str(k):n for k,n in sorted(widths.items())},minimum_within_08=hits[0]if hits else None,
                under_015=tight,thin=sum(n for k,n in widths.items()if k<.14999))

def openings(d,side,pads,vias):
    mask=pieces(list(marks(d,side+'_Mask')))
    paste=pieces(list(marks(d,side+'_Paste')))
    webs_report=webs(mask)
    screen=print_check(d,side,mask)
    mask_shape=sh.STRtree([g for _,g in mask])
    outside=[]
    ratios=[]
    for m in paste:
        g=m[1]
        ov=sh.union_all([mask[j][1] for j in mask_shape.query(g,predicate='intersects')])
        if g.difference(ov).area>.00001:outside.append(tag(m))
        ratios.append([round(g.area/g.length,7),tag(m),round(g.area,7),round(g.length,7)])
    via_holes=[sh.Point(v.x,-v.y).buffer(v.drill/2,quad_segs=48)for v in vias]
    holes=sh.STRtree(via_holes)
    opened=[];printed=[];risk=[]
    for group,items in [(opened,mask),(printed,paste)]:
        for m in items:
            for j in holes.query(m[1],predicate='intersects'):
                overlap=m[1].intersection(via_holes[j]).area
                if overlap>1e-6:group.append([tag(m),tag(['via',via_holes[j]]),round(overlap,6)])
    for q in pads:
        if q.kind!='smd' or not q.number or side+'.Cu' not in q.layers:continue
        m=(q.ref+'.'+q.number,sh.affinity.scale(q.geom,1,-1,origin=(0,0)))
        for j in holes.query(m[1],predicate='intersects'):
            if m[1].intersection(via_holes[j]).area>1e-6:risk.append([tag(m),tag(['via',via_holes[j]])])
    return dict(narrow_mask_bounds=collections.Counter(a for a,g in mask if min(g.bounds[2]-g.bounds[0],g.bounds[3]-g.bounds[1])<.24999),mask=webs_report,print=screen,paste_count=len(paste),outside=outside,via_mask=opened,via_paste=printed,
                via_smd=risk,min_area_perimeter=min(ratios,default=None),
                stencil=[dict(mm=t,below_066=sum(a[0]/t<.66 for a in ratios))for t in (.10,.12,.125,.15)])
