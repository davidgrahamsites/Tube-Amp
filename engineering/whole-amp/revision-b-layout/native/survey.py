"""Read board features from KiCad in mm. Keep real holes separate from mask-free extensions."""
from collections import Counter
import sys
from assemble import IO,E,read,k,sha,dump,pcb,NAMES
from shapes import size
from validate import load


def pad(p):
    if not p.IsOnLayer(k.F_Cu) and not p.GetDrillSize().x:
        return None
    x,y=k.ToMM(p.GetPosition())
    w,h=k.ToMM(p.GetSize())
    dx,dy=k.ToMM(p.GetDrillSize())
    a=p.GetOrientationDegrees()
    assert abs(a/90-round(a/90))<1.e-7
    if round(a)%180:w,h,dx,dy=h,w,dy,dx
    kind=p.GetShape()
    r=0.
    if kind in (k.PAD_SHAPE_CIRCLE,k.PAD_SHAPE_OVAL):
        r=min(w,h)/2
    elif kind==k.PAD_SHAPE_ROUNDRECT:
        r=k.ToMM(p.GetRoundRectCornerRadius())
    else:assert kind==k.PAD_SHAPE_RECT,kind
    n=p.GetNetname()
    return [p.GetNumber(),'' if n.startswith('unconnected-(') else n,x,y,w,h,round(r,6),dx,dy,
            int(p.IsOnLayer(k.F_Mask))]


def feature(fp):
    assert fp.GetLayer()==k.F_Cu
    fp.BuildCourtyardCaches()
    poly=fp.GetCourtyard(k.F_CrtYd)
    box=size(poly.BBox()) if poly.OutlineCount() else size(fp.GetBoundingBox(False,False))
    rows=[v for v in map(pad,fp.Pads()) if v]
    return dict(origin=[*k.ToMM(fp.GetPosition()),fp.GetOrientationDegrees()],box=box,
        pads=sorted(rows),model=bool(fp.Models().size()),sheet=str(fp.GetSheetname()))


def survey(tag):
    board,data,src,place,plan=load(tag)
    audit=read(E/(tag+'-audit.json'))
    assert audit['pcb_hash']==data['pcb_hash']
    parts={fp.GetReference():feature(fp) for fp in board.GetFootprints()}
    assert len(parts)==audit['parts']
    cfg=read(IO/'datum.json')[tag]
    profile=cfg['outline']
    contour=Counter((tuple(a),tuple(b)) for a,b in zip(profile,profile[1:]+profile[:1]))
    actual=Counter((tuple(k.ToMM(d.GetStart())),tuple(k.ToMM(d.GetEnd()))) for d in board.GetDrawings()
                   if d.GetLayer()==k.Edge_Cuts)
    assert actual==contour
    # Match track centerlines and diameters after KiCad has refilled every zone.
    stack=[k.F_Cu]+[getattr(k,'In'+str(i)+'_Cu') for i in range(1,data['layers']-1)]+[k.B_Cu]
    lines=[]
    holes=[]
    for t in board.GetTracks():
        net=t.GetNetname()
        if isinstance(t,k.PCB_VIA):
            holes.append([net,*k.ToMM(t.GetPosition()),k.ToMM(t.GetWidth()),k.ToMM(t.GetDrillValue())])
        else:
            lines.append([net,stack.index(t.GetLayer()),*k.ToMM(t.GetStart()),*k.ToMM(t.GetEnd()),k.ToMM(t.GetWidth())])
    def keys(items):
        return Counter(tuple([row[0]]+[round(v,5) for v in row[1:]]) for row in items)
    for field,values in [('tracks',lines),('vias',holes)]:
        assert keys(plan[field])==keys(values),(tag,field,(keys(plan[field])-keys(values)).most_common(3))
    print(tag,len(parts),'parts',sum(p['model'] for p in parts.values()),'model links',
         len(lines),'tracks',len(holes),'vias',flush=True)
    dump(E/(tag+'-geometry.json'),dict(pcb_hash=sha(pcb(tag)),audit_hash=sha(E/(tag+'-audit.json')),
        outline=profile,layers=[board.GetLayerName(i) for i in stack],
        parts={r:parts[r] for r in sorted(parts)},release=False))


if __name__=='__main__':
    for t in (sys.argv[1:] or NAMES):survey(t)
