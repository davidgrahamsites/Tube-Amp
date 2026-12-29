"""Lead forms and polarity marks for the discrete cases in the drawing register."""
from solids import Part,V,box,joined,post
import math

def polymer(p):
    # 0606 base. Pin 2 (-) faces the contrasting stripe on the can.
    assert [(n,x>0)for n,x,y in p.pins]==[('1',False),('2',True)]
    floor=p.stand
    a=p.x/2
    pts=[(-a,-a+1.02),(-a+1.02,-a),(a,-a),(a,a),(-a+1.02,a),(-a,a-1.02)]
    base=Part.makePolygon([V(x,y,floor) for x,y in pts+[pts[0]]])
    p.put(Part.Face(base).extrude(V(0,0,.57)),'ink')
    p.put(post(0,0,floor+.57,5.94,.22),'graphite')
    lid=post(0,0,floor+.79,6.3,p.z-floor-.79)
    stripe=box(2.67,0,p.z-.014,1.35,6,.014).common(lid)
    p.put(lid.cut(stripe),'aluminum')
    p.put(stripe,'ink')
    for n,x,y in p.pins:
        p.put(box(math.copysign((p.spec['span']-p.spec['foot'])/2,x),0,0,p.spec['foot'],p.d,floor),'tin','pin'+n)

def smb(p):
    slab=box(0,0,p.stand,p.x,p.y,p.z-p.stand,.14)
    stripe=box(-p.x*.323,0,p.z-.01,.43,p.y*.84,.01)
    p.put(slab.cut(stripe),'black')
    p.put(stripe,'ceramic')
    h=p.spec['span']/2;w=p.spec['foot'];g=p.spec['gauge']
    for n,x,y in p.pins:
        s=math.copysign(1,x)
        foot=box(s*(h-w/2),0,0,w,p.d,g)
        bend=box(s*(h-g/2),0,0,g,p.d,p.z/2)
        tag=box(s*(h+p.x/2)/2,0,p.z/2-g,h-p.x/2,p.d,g)
        p.put(joined(foot,bend,tag),'tin','pin'+n)

def crimped(p):
    p.put(box(p.cx,p.cy,p.stand,p.x,p.y,p.z,.59),'orange')
    for n,x,y in p.pins:
        ex=p.cx+math.copysign(1.21,x-p.cx)
        p.wire(n,[(x,y,-2.6),(x,y,.58),(ex,y,1.68),(ex,y,p.stand)],.45)

def cutfilm(p):
    p.put(box(p.cx,p.cy,p.stand,p.x,p.y,p.z,.28),'pet')
    for n,x,y in p.pins:
        p.put(post(x,y,p.stand-4,p.d,4),'tin','pin'+n)

def inductor(p):
    body=box(0,0,p.stand,p.x,p.y,p.z-p.stand,.44)
    # The ferrite seams and marking pad are illustrative. Use the drawing for the date code.
    seam=box(0,0,1.67,p.x+.1,p.y+.1,.055).common(body)
    p.put(body.cut(seam),'graphite')
    p.put(seam,'ink')
    h=p.spec['span']/2;w=p.spec['foot']
    for n,x,y in p.pins:
        s=math.copysign(1,x)
        pad=box(s*(h-w/2),0,0,w,p.d,p.stand)
        riser=box(s*(h+p.x/2)/2,0,0,h-p.x/2,p.d,p.z*.71)
        p.put(joined(pad,riser),'tin','pin'+n)

BUILD={'polymer':polymer,'smb':smb,'crimped':crimped,'cutfilm':cutfilm,'HCI':inductor}
