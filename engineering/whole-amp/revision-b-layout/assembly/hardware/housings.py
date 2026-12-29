"""JST housing studies. Shape the tongue separately from the grip. Dimensions in mm."""
from forms import *
def row(s):
    return [(i-(s['circuits']-1)/2)*s['pitch']for i in range(s['circuits'])]
def finish(p,s,solid,offset,depth,opening,z0=.21):
    # Model a small contact entrance and a separate rear cavity. Keep them continuous.
    x,y,z=s['nominal']
    axes=[]
    for a in row(s):
        solid=solid.cut(box(a,offset,-.5,opening,opening,z+1))
        solid=solid.cut(box(a,offset,z-depth,s['bore'],s['bore'],depth+.5))
        p.put(ring(a,offset,z-.96,s['bore']*.92,s['bore']*.69,.62),'tin')
        axes.append([a,offset,z0])
    p.put(solid.removeSplitter(),'ceramic')
    return dict(datums=axes,probe=opening*.31)

def xh(p,s):
    x,y,z=s['nominal']
    # XH housing page 2. B is 1.6 mm smaller than C. Use the 4.10 mm section at the contact end.
    a=x-1.6
    nose=roundxy(0,0,0,a,4.10,z-.8,.14)
    rim=roundxy(0,0,z-.8,x,y,.8,.18)
    head=nose.fuse(rim)
    for xx in row(s):
        head=head.cut(box(xx,-1.82,2.2,1.20,1.22,2.4))
        head=head.fuse(box(xx,-2.41,z-2.15,.79,.8,1.37))
    return finish(p,s,head,.575,2.5,1.38)
def ph(p,s):
    x,y,z=s['nominal']
    # PH section. The leading edge has a step. The projections over the wire openings add 0.5 mm.
    body=roundxy(0,-.03,.68,x-1.16,3.23,4.44,.12)
    rim=roundxy(0,0,5.12,x,4.5,1.23,.14)
    head=body.fuse(rim)
    for xx in row(s):
        skirt=roundxy(xx,-1.07,0,1.46,1.07,.72,.09)
        head=head.fuse(skirt).fuse(roundxy(xx,.48,6.34,1.86,2.12,.51,.09))
        head=head.cut(box(xx,-1.53,2.14,.91,.84,1.91))
    return finish(p,s,head,.55,1.92,1.02)
def eh(p,s):
    x,y,z=s['nominal']
    # A 0.6 mm shoulder and an open, stepped face. Check the latch direction on a sample.
    head=roundxy(0,-.04,.54,x-1.64,2.98,5.94,.09)
    head=head.fuse(roundxy(0,0,6.47,x,y,.63,.12))
    for xx in row(s):
        head=head.fuse(roundxy(xx,-1.34,0,1.78,.71,.65,.1))
        head=head.cut(box(xx,-1.41,2,1.1,.64,2.65))
    return finish(p,s,head,.40,1.8,1.12)

def vh(p,s):
    # VHR-2N. The box is 5.7 mm deep with a separate locking arm on the header wall side.
    x,y,z=s['nominal']
    barrel=roundxy(0,-2.40,0,x,5.70,z,.17)
    # Keep the nose sockets separate. These are illustrative reliefs.
    for side in (-1,1):
        barrel=barrel.cut(box(side*(x/2-.38),-2.4,-.1,.82,6.4,2.91))
    latch=joined(box(0,2.52,8.10,2.98,4.32,1.05),box(0,4.96,3.8,2.98,.58,7.18),
        box(0,4.49,3.8,2.98,.52,.7),box(0,4.73,9.42,2.98,.68,1.56))
    return finish(p,s,barrel.fuse(latch),-1.5,4,1.94)
