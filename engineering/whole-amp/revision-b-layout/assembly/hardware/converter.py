"""THM 15-2412WI, single output, without remote control. Draw from the bottom view."""
from forms import *
from math import pi
# Bottom drawing in mm. Coordinates increase from left to right and top to bottom.
# Keep the absent position for the optional remote. A position is not a net.
POSITIONS={1:(20.32,2.54),2:(15.24,2.54),3:(22.86,38.10),4:(12.70,38.10),5:(2.54,38.10),6:(5.08,2.54)}
def center(pos):
    u,v=POSITIONS[pos]
    # In the bottom view, +Y points right and +X points up. Y cross X = -Z.
    return round(20.30-v,5),round(u-12.70,5)
def build(p,d):
    # Flat seat. The tiny case edge radius is illustrative.
    p.put(box(0,0,0,40.6,25.4,10.2,.44),'graphite','case')
    for k in range(1,6):p.put(post(*center(k),-5.6,1,5.6),'tin','lead '+str(k))
    return dict(pin_locations={str(i):list(center(i))for i in range(1,6)},remote_missing=list(center(6)))
def check(shape):
    base=[a for a in shape.Solids if a.BoundBox.ZMin>=-.0001]
    pins=[a for a in shape.Solids if a.BoundBox.ZMin<-.0001]
    assert len(base)==1 and len(pins)==5
    assert bounds(base[0])==[-20.3,-12.7,0,20.3,12.7,10.2]
    points={}
    for k,(u,v) in POSITIONS.items():
        # Measure each pin independently against the source, without trusting solid order.
        target=[round(20.30-v,5),round(u-12.7,5)]
        found=[a for a in pins if (a.CenterOfMass.x-target[0])**2+(a.CenterOfMass.y-target[1])**2<1e-8]
        if k==6:
            assert not found
            continue
        assert len(found)==1
        obj=found[0];lim=bounds(obj);p=obj.CenterOfMass
        assert lim[2]==-5.6 and lim[5]==0
        assert max(abs(lim[i+3]-lim[i]-1)for i in (0,1))<.0001
        assert abs(obj.Volume-pi*1.4)<.0001
        points[k]=[round(p.y+12.7,5),round(20.3-p.x,5)]
    assert points=={1:[20.32,2.54],2:[15.24,2.54],3:[22.86,38.10],4:[12.7,38.10],5:[2.54,38.10]}
    return dict(view='Bottom',positions=points,diameter=1.0,length=5.6,absent=6,verified=5,
        row_gap_mm=round(points[3][1]-points[1][1],5),
        limits='Five physical lead centers only. The February 7, 2024 single-output drawing controls this trial. No electrical pin map, board footprint or isolation test.')
