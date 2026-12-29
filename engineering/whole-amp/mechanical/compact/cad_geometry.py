"""Build solid gauges. Transform rear-view dimensions to right-handed CAD once."""
import math
import FreeCAD as App
import Part
from geometry import spans, block
import speaker

V=App.Vector

def point(t):
    x,y,z=t
    return V(x,-y,z)

def rect(b):
    return Part.makeBox(*spans(b),point((b[0],b[4],b[2])))

def axial(x,z,r,a,b):
    return Part.makeCylinder(r,b-a,point((x,a,z)),V(0,-1,0))

def rounded(box,i=2):
    r=min(v for j,v in enumerate(spans(box))if j!=i)/2
    center=[(a+b)/2 for a,b in zip(box,box[3:])]
    center[i]=box[i]
    return Part.makeCylinder(r,spans(box)[i],point(center),point([float(n==i)for n in range(3)]))

def adapter(spec,gauge):
    x,z=spec['axis']
    def wall(r,q,a,b):
        return axial(x,z,r,a,b).cut(axial(x,z,q,a-1,b+1))
    # Recess the seat into the old opening. Keep the speaker mounting plane at Y=0.
    ring=wall(160,116,0,2).fuse(wall(118,89,-2,0)).removeSplitter()
    slots=gauge['case']['slot']
    reach=(slots[0]-slots[1])/2
    r=slots[1]/2
    for label,((u,v),size) in speaker.fixings(spec).items():
        if label.startswith('Driver'):
            drill=axial(u,v,2.75,-3,3)
        else:
            offset=V(u-x,0,v-z)
            offset.normalize()
            a=point((u,0,v))
            drill=rect([-r,-1,-reach,r,3,reach])
            drill.rotate(V(),V(0,1,0),math.degrees(math.atan2(offset.x,offset.z)))
            drill.translate(a)
            for sign in (-1,1):
                b=a+offset*(sign*reach)
                drill=drill.fuse(axial(b.x,b.z,r,-1,3))
        ring=ring.cut(drill)
    assert ring.isValid() and len(ring.Solids)==1
    ideal=2*math.pi*(160**2-116**2+118**2-89**2-8*2.75**2)
    ideal-=2*4*(math.pi*r*r+4*r*reach)
    assert abs(ideal-ring.Volume)<.01
    return ring


def laminate(board):
    outer=Part.makePolygon([point(p) for p in board['outline']])
    axis=point(board['axes'][2])
    pcb=Part.Face(outer).extrude(axis*(-board['thickness']))
    # Leave the actual drill size to the board. Use small center marks on the fit gauge.
    for h in board['sites'].values():
        pcb=pcb.cut(Part.makeCylinder(.5,board['thickness']+2,point(h)+axis,axis*(-1)))
    return pcb

def sweep(segments,radius):
    edges=[]
    for seg in segments:
        curve=Part.BezierCurve()
        curve.setPoles([point(t) for t in seg])
        edges.append(curve.toShape())
    spine=Part.Wire(edges)
    a,b=map(point,segments[0][:2])
    circle=Part.Wire([Part.makeCircle(radius,a,b-a)])
    body=spine.makePipeShell([circle],True,False)
    assert body.isValid() and body.Volume>0 and len(body.Solids)==1
    expected=math.pi*radius**2*spine.Length
    assert abs(body.Volume-expected)/expected<.003,(body.Volume,expected)
    return body
