"""Stamped lead models. Use the seated face as z=0 and keep the pin-one dot inside the stated height."""
from solids import Part,V,X,Y,Z,box,post
import math
def lead_section(p,n,x,y,width):
    span=p.spec['span']/2
    root=p.x/2;g=p.spec['gauge'];foot=p.spec['foot']
    # Sweep the sheet through the two sloping bends. The underside overlaps the pad at full width.
    m=span-foot
    hi=(p.z+p.stand)/2
    assert m>root+g/2 and hi>2*g,(p.style,span,m,root,g)
    base=root+g/2+.006
    s=math.copysign(1,x)
    pts=[(root,hi),(base+g/2,hi),(m+g/2,g),(span,g),
         (span,0),(m-g/2,0),(base-g/2,hi-g),(root,hi-g)]
    wire=Part.makePolygon([V(s*u,y-width/2,z)for u,z in pts+[pts[0]]])
    leg=Part.Face(wire).extrude(V(0,width,0))
    assert leg.isValid()
    p.put(leg,'tin','pin'+n)
def wing(p):
    h=p.z-p.stand
    resin=box(0,0,p.stand,p.x,p.y,h)
    # Break the horizontal edges only. Keep vertical faces flat at the leads.
    resin=resin.makeChamfer(min(.12,h*.15),[e for e in resin.Edges if e.BoundBox.ZLength<1e-6])
    d=max(.17,min(.43,p.x*.16))
    x=-p.x/2+1.24*d;y=p.y/2-1.24*d
    mark=post(x,y,p.z-.015,d,.015)
    p.put(resin.cut(mark),'black')
    p.put(mark,'steel')
    for n,x,y in p.pins:
        if p.spec.get("part_pitch"):y=math.copysign(p.pitch,y) if y else 0
        else:assert abs(y/p.pitch-round(y/p.pitch*2)/2)<.001
        lead_section(p,n,x,y,p.d)
def diode(p):
    resin=box(0,0,p.stand,p.x,p.y,p.z-p.stand,.065)
    stripe=box(-p.x*.315,0,p.z-.018,p.x*.115,p.y*.84,.018)
    p.put(resin.cut(stripe),'graphite')
    p.put(stripe,'ceramic')
    for n,x,y in p.pins:lead_section(p,n,x,y,p.d)
def tab(p):
    p.put(box(0,0,p.stand,p.x,p.y,p.z-p.stand,.09),'black')
    for n,x,y in p.pins:lead_section(p,n,x,y,3.45 if x>0 else p.d)
def rotated(p):
    """The same AOS package on the quarter-turn Power footprint."""
    before=p.pins
    p.pins=[(n,y,-x)for n,x,y in before]
    wing(p)
    for sh in p.shapes:sh.rotate(V(),Z,90)
    p.pins=before
BUILD={'wing90':rotated,'wing':wing,'striped':diode,'SOT223':tab}
