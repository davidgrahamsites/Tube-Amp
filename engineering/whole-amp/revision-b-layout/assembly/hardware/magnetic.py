"""Chassis magnetics. Manufacturer dimensions set case size and exact foot centers."""
from forms import *

def ei(p,d):
    w,a,h=d['nominal']
    pitch,span=d['mount']
    slot_w,slot_l=d['slot']
    # A, B and C are dimensioned. Partition within the case is an illustration.
    core=a*.438
    sheet=min(w*.017,1.5)
    part=(a-core-2*sheet)/2
    z0=sheet+.9
    hh=h-z0-.08
    p.put(box(0,0,z0,w,core,hh,.38),'frame')
    for i in range(14):
        s=(i-6.5)*core/14
        p.put(box(0,s,h-.08,w*.972,.16,.025),'strap')
    for sign in (-1,1):
        near=core/2+sheet
        c=(a/2+near)/2
        z=h*.09
        bell=box(0,sign*c,z,w*.815,part,h*.801,min(part*.32,6.6))
        p.put(bell,'bell')
        joint=box(0,sign*(core+sheet)/2,sheet,w,sheet,h-sheet,.15)
        p.put(joint,'enamel')
        # Opposite mounting feet. Slots are parallel to the bobbin axis.
        half=span/2+slot_l/2+(2 if w<70 else 3)
        assert half<a/2
        width=half-core/2
        foot=roundxy(0,sign*(core/2+width/2),0,w,width,sheet,2.1)
        for v in (-1,1):
            foot=foot.cut(capsule(v*pitch/2,sign*span/2,-.2,slot_w,slot_l,sheet+.4))
            for t in (-1,1):
                x=v*pitch/2
                z=h*(.5+t*.427)
                head=fastener(0,0,0,5.4 if w<70 else 7.4,1.62)
                head.rotate(V(),X,-90*sign)
                head.translate(V(x,sign*near,z))
                p.put(head,'steel')
        p.put(foot,'enamel')
    p.put(box(0,0,h-.055,w*.79,core*.755,.055,.015),'ink')
    return dict(datums=[[x*pitch/2,y*span/2,0]for x in (-1,1)for y in (-1,1)],probe=slot_w*.4)

def toroid(p,d):
    # Triad maximum wrapped coil and mounting allowance. The bolt is a separate item.
    case=ring(0,0,1,88,26,51)
    case=case.makeFillet(5.5,[e for e in case.Edges if e.BoundBox.ZLength<.01])
    p.put(case,'wax')
    p.put(ring(0,0,0,64,6.8,1),'ink')
    p.put(ring(0,0,52,64,6.8,.9),'ink')
    p.put(ring(0,0,52.9,57,6.8,1.1),'steel')

    return dict(datums=[[0,0,0]],probe=3.)
def mable(p,d):
    # Show only the reserved shape. The owner has measured a ratio, not the lamination stack.
    w,l,h=d['nominal']
    for i in [-1,1]:
        for j in [-1,1]:
            p.put(box(i*(w-.85)/2,j*(l-.85)/2,0,.85,.85,h),'brass')
    for z in [.425,h-.425]:
        for i in [-1,1]:
            p.put(box(i*(w-.85)/2,0,z-.425,.85,l-1.7,.85),'brass')
            p.put(box(0,i*(l-.85)/2,z-.425,w-1.7,.85,.85),'brass')
    return {}
MAGNETS=dict(ei=ei,toroid=toroid,reservation=mable)
