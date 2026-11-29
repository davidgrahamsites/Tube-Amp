"""Place bodies in millimetres. Check conservative rectangular pad envelopes on a 1 mm grid."""
import math
import numpy as np


def envelope(item):
    box = item.GetBoundingBox(False, False) if hasattr(item,'Pads') else item.GetBoundingBox()
    return tuple(i/1e6 for i in (box.GetX(), box.GetY(), box.GetWidth(), box.GetHeight()))


def pins(f):
    return [(p.GetNetname(), envelope(p)) for p in f.Pads()]


def place_group(parts, zone, occupied, placed, hv, move, target, walls=()):
    from collections import defaultdict
    x0,y0,zw,zh = zone
    common = {'', 'GND', '+5V', '+12V', '+15V', '-15V'}
    matching = defaultdict(list)
    existing = []
    def remember(f):
        for net, rect in pins(f):
            existing.append((net,rect))
            x,y,w,h=rect
            if net not in common:
                matching[net].append((x+w/2,y+h/2))
    for f in placed:
        remember(f)
    locals_by_chip={'U1':['C351'],'U2':['C352'],'U3':['C353'],'U5':['C205','C206'],
                    'U7':['C213'],'U10':['C610','C611'],'U11':['C612','C613'],'U12':['C614','C615']}
    companions={ref:chip for chip,refs in locals_by_chip.items() for ref in refs}
    by_ref={f.GetReference():f for f in parts}
    chips={f.GetReference():f for f in placed}
    film_refs={'C12','C13','C25','C26'}
    films=[]
    ordered=sorted(parts,key=lambda f:(-round(math.prod(envelope(f)[2:]),2), -int(any(net in hv for net,_ in pins(f))), f.GetReference()))
    pending=[by_ref[ref] for chip in chips for ref in locals_by_chip.get(chip,[]) if ref in by_ref]
    for item in ordered:
        if item.GetReference() in companions: continue
        pending.append(item)
        pending.extend(by_ref[ref] for ref in locals_by_chip.get(item.GetReference(),[]) if ref in by_ref)
    assert len(pending)==len(parts)
    for f in pending:
        rotation = f.GetOrientationDegrees()
        preferred_x,preferred_y = target[f.GetReference()]
        best = None
        for rot in (rotation,rotation+90,rotation+180,rotation+270):
            f.SetOrientationDegrees(rot)
            bx,by,w,h=envelope(f)
            pitch=0.5 if walls and w*h < 110 else 1
            xx,yy=np.meshgrid(np.arange(x0,x0+zw-w+0.001,pitch),np.arange(y0,y0+zh-h+0.001,pitch))
            ok=np.ones(xx.shape,dtype=bool)
            for x,y,rw,rh in occupied:
                gap=0.65
                ok &= (xx+w+gap<=x)|(xx>=x+rw+gap)|(yy+h+gap<=y)|(yy>=y+rh+gap)
            if f.GetReference() in film_refs:
                for x,y,rw,rh in films:
                    dx=np.maximum(0,np.maximum(x-xx-w,xx-x-rw))
                    dy=np.maximum(0,np.maximum(y-yy-h,yy-y-rh))
                    ok &= dx*dx+dy*dy>=10**2
            x,y=xx[ok],yy[ok]
            score=3*(y+h/2) + 0.45*x + 0.14*(abs(x+w/2-preferred_x)+abs(y+h/2-preferred_y))
            for net,(px,py,pw,ph) in pins(f):
                left,top=x+px-bx,y+py-by
                if net in hv:
                    for ax,ay,aw,ah in walls:
                        dx=np.maximum(0,np.maximum(ax-left-pw,left-ax-aw))
                        dy=np.maximum(0,np.maximum(ay-top-ph,top-ay-ah))
                        score[dx*dx+dy*dy < 5.55**2]=np.inf
                mate=chips.get(companions.get(f.GetReference()))
                if mate is not None:
                    candidate=[(a+c/2,b+d/2) for n,(a,b,c,d) in pins(mate) if n==net]
                    if candidate:
                        score+=50*np.minimum.reduce([abs(left+pw/2-a)+abs(top+ph/2-b) for a,b in candidate])
                if matching[net]:
                    score+=np.minimum.reduce([abs(left+pw/2-a)+abs(top+ph/2-b) for a,b in matching[net]])/max(1,len(list(f.Pads())))
                for other,(ax,ay,aw,ah) in existing:
                    if net==other or (net not in hv and other not in hv): continue
                    dx=np.maximum(0,np.maximum(ax-left-pw,left-ax-aw))
                    dy=np.maximum(0,np.maximum(ay-top-ph,top-ay-ah))
                    score[dx*dx+dy*dy < 5.52**2]=np.inf
            if score.size:
                idx=int(np.argmin(score))
                proposal=(score[idx],rot,float(x[idx]),float(y[idx]))
                if np.isfinite(proposal[0]) and (best is None or proposal<best):
                    best=proposal
        if best is None:
            raise ValueError('No legal location for '+f.GetReference()+' in '+str(zone))
        _,rot,x,y=best
        f.SetOrientationDegrees(rot)
        move(f,x,y)
        occupied.append(envelope(f))
        chips[f.GetReference()]=f
        if f.GetReference() in film_refs:
            films.append(envelope(f))
        placed.append(f)
        remember(f)
