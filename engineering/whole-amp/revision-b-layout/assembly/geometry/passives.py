"""Lead forming, insulating sleeves and passive package bodies."""
import math
from solids import V,Part,X,Z,post,bar,box,joined
AXIAL={'metal','oxide','cement','hvr','rectifier','zener','block','tubular'}
RADIAL={'wima','poly','ceramic','pet','film','tdk','link','can','snap'}
def axial(p):
    u,v,h=p.x,p.y,p.z
    x,y=p.cx,p.cy
    z=p.stand+h/2
    if p.style=='block':
        p.put(box(x,y,p.stand,u,v,h,.38),'ceramic')
    else:
        # Geometric end caps only. Avoid suggesting an electrical resistor color code.
        bands=([(.1,.96,p.style),(.105,1,'aluminum'),(.795,.96,p.style)]
               if p.style in ('rectifier','zener') else
               [(.045,.93,'steel'),(.91,1,p.style),(.045,.93,'steel')]if p.style=='tubular'else
               [(.095,.92,p.style),(.81,1,p.style),(.095,.92,p.style)]if p.style=='cement'else
               [(.055,.93,p.style),(.11,1,p.style),(.67,.905,p.style),(.11,1,p.style),(.055,.93,p.style)])
        start=x-u*.5
        for width,d,color in bands:
            span=width*u
            p.put(bar(start+span*.5,y,z,v*d,span),color)
            start+=span
    for n,lx,ly in p.pins:
        edge=x+math.copysign(u*.5,lx-x)
        p.wire(n,[(lx,ly,-2.5),(lx,ly,z),(edge,ly,z)],p.d*1.35)
def can(p):
    # The stripe faces the negative terminal. Use a scored lid for the visual model only.
    x,y,z,r,h=p.cx,p.cy,p.stand,p.x*.5,p.z
    d=p.x
    p.put(post(x,y,z,d*.92,.26),'ink')
    p.put(post(x,y,z+.26,d,.36),'can')
    p.put(post(x,y,z+.62,d*.968,.42),'can')
    for a,tone,amt in [(23,'can',314),(-23,'aluminum',46)]:
        body=Part.makeCylinder(r,h-1.29,V(x,y,z+1.04),Z,amt)
        body.rotate(V(x,y,0),Z,a)
        p.put(body,tone)
    top=z+h-.25
    rim=post(x,y,top,d,.25).cut(post(x,y,top-.2,d*.892,.65))
    p.put(rim,'can')
    cap=post(x,y,top,d*.892,.19)
    for angle in (45,-45):
        groove=box(x,y,top+.12,d*.66,.024*d,.16)
        groove.rotate(V(x,y,0),Z,angle)
        cap=cap.cut(groove)
    p.put(cap,'aluminum')
def radial(p):
    x,y,z=p.cx,p.cy,p.stand
    if p.style in ('can','snap'):can(p)
    elif p.style=='ceramic':
        p.put(box(x,y,z,p.x,p.y,p.z,1.25),'orange')
    else:
        p.put(box(x,y,z,p.x*.96,p.y*.93,.18),'graphite')
        p.put(box(x,y,z+.18,p.x,p.y,p.z-.18,min(.37,p.y*.065)),p.style)
    for n,lx,ly in p.pins:
        ex=x+math.copysign(p.pitch*.5,lx-x)
        if p.style=='snap':
            p.put(box(lx,ly,-4,1.3,.8,4),'tin','pin'+n)
        elif abs(ex-lx)<.002:
            p.put(post(lx,ly,-2.6,p.d,z+2.6),'tin','pin'+n)
        else:
            p.wire(n,[(lx,ly,-2.6),(lx,ly,.8),(ex,ly,z-.9),(ex,ly,z)],p.d*1.1)
def chip(p):
    x,y,h=p.x,p.y,p.z
    if p.style=='coil':
        p.put(box(0,0,.2,x,y,h-.2,.5),'graphite')
        p.put(post(-x*.32,y*.3,h,.5,.012),'aluminum')
        for n,lx,ly in p.pins:p.put(box(lx,ly,0,1.3,5.3,.2),'tin','pin'+n)
    elif p.style=='sma':
        p.put(box(0,0,.18,x,y,h-.18,.25),'black')
        p.put(box(-x*.31,0,h,.48,y*.74,.015),'ceramic')
        for n,lx,ly in p.pins:
            p.put(joined(box(math.copysign(2.08,lx),0,0,1.43,1.56,.18),
                         box(math.copysign(2.53,lx),0,.18,.53,1.56,.81)),'tin','pin'+n)
    elif p.style=='chip':
        w=x*.157
        p.put(box(0,0,.02,x-2*w,y,h*.75),'ceramic')
        p.put(box(0,0,.02+h*.75,x-2*w,y,h*.25-.02,.02),'graphite')
        for n,lx,ly in p.pins:p.put(box(math.copysign((x-w)*.5,lx),0,0,w,y,h,.032),'tin','pin'+n)
    else:raise KeyError(p.style)
