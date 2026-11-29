"""Find unobstructed front-side reference labels near their packages."""
import numpy as np
import pcbnew as k


def bounds(item):
    b=item.GetBoundingBox()
    return tuple(v/1e6 for v in (b.GetX(),b.GetY(),b.GetWidth(),b.GetHeight()))


def position(board, width, height):
    occupied=[]
    fields=set()
    fps=sorted(board.GetFootprints(),key=lambda p:p.GetReference())
    for f in fps:
        for field in f.GetFields():
            uid=field.m_Uuid.AsString()
            if uid in fields:
                field.ResetUuid()
            fields.add(field.m_Uuid.AsString())
        occupied.extend(bounds(p) for p in f.Pads())
        occupied.extend(bounds(g) for g in f.GraphicalItems() if g.GetLayer()==k.F_SilkS)
    for f in fps:
        ref=f.Reference()
        if not ref.IsVisible() or ref.GetLayer()!=k.F_SilkS: continue
        ref.SetTextAngle(k.EDA_ANGLE(0,k.DEGREES_T))
        x0,y0,w,h=bounds(ref)
        p=ref.GetPosition()
        dx,dy=p.x/1e6-x0,p.y/1e6-y0
        box=f.GetBoundingBox(False,False)
        cx,cy=box.GetCenter().x/1e6,box.GetCenter().y/1e6
        mw,mh=box.GetWidth()/1e6,box.GetHeight()/1e6
        xx,yy=np.meshgrid(np.arange(max(.3,cx-mw/2-25),min(width-w-.3,cx+mw/2+25),.5),
                          np.arange(max(.3,cy-mh/2-25),min(height-h-.3,cy+mh/2+25),.5))
        ok=np.ones(xx.shape,dtype=bool)
        for x,y,aw,ah in occupied:
            ok &= (xx+w+.22<=x)|(xx>=x+aw+.22)|(yy+h+.22<=y)|(yy>=y+ah+.22)
        a,b=xx[ok],yy[ok]
        if a.size:
            # Prefer the top/bottom edge, keep the association legible.
            score=(a+w/2-cx)**2+(b+h/2-cy)**2
            idx=np.argmin(score)
            ref.SetPosition(k.VECTOR2I(round((a[idx]+dx)*1e6),round((b[idx]+dy)*1e6)))
        occupied.append(bounds(ref))
