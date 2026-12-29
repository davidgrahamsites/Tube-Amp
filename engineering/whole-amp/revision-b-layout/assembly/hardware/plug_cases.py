"""Geometric studies of loose housings and uncrimped contacts, in mm."""
from forms import *
import housings
def x_sites(s):
    return [(i-(s['circuits']-1)/2)*s['pitch']for i in range(s['circuits'])]
def plastic(p,s):
    code=s['key'][:2]
    if code in ('VH','EH','XH','PH'):return getattr(housings,code.lower())(p,s)
    assert code=='KK'
    x,y,z=s['nominal'];pitch=s['pitch'];r=s['bore']
    bh=y*(.59 if s['key']=='VH2'else .77)
    body=roundxy(0,0,0,x-.85,bh,z-.62,.18)
    lip=roundxy(0,0,z-.62,x,y,.62,.18)
    body=body.fuse(lip)
    width=min(2.8,pitch*.75)
    stop=box(0,-(y+bh)/4,z*.38,width,(y-bh)/2,z*.53)
    body=body.fuse(stop)
    axes=[]
    for a in x_sites(s):
        body=body.cut(box(a,0,-1,r,r,z+2))
        body=body.cut(box(a,bh/2,z*.22,r*.54,1.75,z*.48))
        axes.append([a,0,.21])
        p.put(ring(a,0,z-.95,r*.95,r*.68,.66),'tin')
    p.put(body.removeSplitter(),'ceramic')
    return dict(datums=axes,probe=r*.27)
def twin(p,s):
    w,d,h=s['nominal']
    # Separate the four 3 mm pitch towers. Keep the approximate contacts clear of the plastic.
    rear=6.43
    head=roundxy(0,-1.98,rear,w,6.85,h-rear,.28)
    axes=[]
    for i in (-1,1):
        for j in (-1,1):
            x=i*1.5;y=j*1.5-1.98
            tip=roundxy(x,y,0,2.26,2.26,rear+.05,.09)
            head=head.fuse(tip)
            head=head.cut(box(x,y,-1,1.76,1.76,h+2))
            head=head.cut(box(x,y,rear,2.3,2.3,h-rear+1))
            p.put(ring(x,y,h-2,2.26,1.49,1.7),'steel')
            axes.append([x,y,.2])
    lock=joined(box(0,2.98,7.28,3.86,3.27,1.19),box(0,4.28,2.51,3.86,.87,10.49),
                box(0,4.775,11,3.86,1.26,2),box(0,3.98,2.52,3.86,.76,.66))
    p.put(head.fuse(lock).removeSplitter(),'ink')
    return dict(datums=axes,probe=.66)
def terminal_face(x,width,depth):
    # Keep the main wall flat and the end rounded, as on the GM family section.
    # Study a stepped crown. The dimensions here are assumptions. Retain the broader trial as a sensitivity case.
    a=width/2.0
    p,q,r,u,v,t=[V(x+dx,dy,0) for dx,dy in ((-a,.91),(a,.91),(a,5.86),(1.88,5.86),(-1.88,5.86),(-a,5.86))]
    crown=Part.Arc(u,V(x,6.42,0),v).toShape()
    wall=Part.Wire([Part.makeLine(p,q),Part.makeLine(q,r),Part.makeLine(r,u),crown,Part.makeLine(v,t),Part.makeLine(t,p)])
    return Part.Face(wall).extrude(V(0,0,depth))
def screw(p,s):
    x,y,z=s['nominal']
    pitch=s['pitch'];d=s['bore']
    large=s['key']=='PC2'
    color='teal';nose=15.2 if large else 8.4 if s['key']=='MS5' else 8.3
    h=z-nose
    offset=0 if large else 3.8
    b=roundxy(0,0,nose,x,y,h,.44)
    axes=[]
    for a in x_sites(s):
        w=min(x/s['circuits']-.22,pitch*.91,5.32 if not large else 9.6)
        front=roundxy(a,offset,0,w,y*.48,nose,.67) if large else terminal_face(a,w,nose)
        b=b.fuse(front)
        b=b.cut(post(a,offset,-.1,d,nose+.2))
        p.put(ring(a,offset,.45,d*.96,d*.68,nose*.74),'brass')
        axes.append([a,offset,.29])
        # Recess the moving clamp on the screw face. Indicate the wire entry above.
        b=b.cut(post(a,y*.19,z-h*.32,d*1.09,h*.4))
        p.put(ring(a,y*.19,z-h*.29,d,d*.76,h*.20),'brass')
        face=post(0,0,0,d*1.1,y*.16)
        face.rotate(V(),X,90)
        face.translate(V(a,-y*.35,z-h*.56))
        b=b.cut(face)
        head=fastener(0,0,0,d*.96,y*.093)
        head.rotate(V(),X,90);head.translate(V(a,-y*.36,z-h*.56))
        p.put(head,'tin')
    for a in x_sites(s)[:-1]:
        b=b.cut(box(a+pitch/2,-y*.49,nose+.41,.33,.93,h-.42))
    p.put(b.removeSplitter(),color)
    return dict(datums=axes,probe=d*.29)
def crimp(p,s):
    w,d,h=s['nominal'];wall=min(w*.115,.22)
    front=roundxy(0,0,0,w*.86,d*.80,h*.49,wall)
    pocket=box(0,0,-1,w*.86-2*wall,d*.80-2*wall,h*.52+1)
    front=front.cut(pocket).cut(box(0,d*.4,0,.22,d*.34,h*.49))
    bridge=box(0,-d*.4+wall*.5,h*.48,w*.73,wall,h*.52)
    body=front.fuse(bridge)
    for start,length,height in [(.57,.16,.76),(.80,.2,1)]:
        z=h*start
        U=box(0,d*(height-.8)*.5,z,w,d*height,h*length)
        U=U.cut(box(0,d*(height-.8)*.5+wall,z-.2,w-2*wall,d*height,h*length+.4))
        body=body.fuse(U)
    p.put(body.removeSplitter(),'tin')
    return {}
METHODS=dict(jstplug=plastic,micro=twin,screw=screw,crimp=crimp)
