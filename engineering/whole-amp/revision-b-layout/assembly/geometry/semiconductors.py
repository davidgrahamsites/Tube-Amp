"""Power and surface mount semiconductor cases. Exclude paste apertures and extra copper."""
import math
from solids import V,Y,Part,box,post,joined,rectangle
def mould(p,base):
    p.put(box(0,0,base,p.x,p.y,p.z-base,.07 if p.z<1.5 else .16),'black')
    r=min(.48,p.x*.12)
    p.put(post(-p.x*.5+r,p.y*.5-r,p.z,r,.012),'steel')
def flat(p):
    mould(p,.076)
    seen=set()
    for n,x,y in sorted(p.pins,key=lambda t:math.hypot(t[1],t[2])):
        if n in seen:continue
        seen.add(n)
        i=int(n)
        if p.style=='qfn':
            if i==25:w,h=2.55,3.55
            elif i<=7 or 13<=i<=19:w,h=.4,.21;x=math.copysign(1.8,x)
            else:w,h=.21,.4;y=math.copysign(2.3,y)
        elif p.style=='dfn':
            x=math.copysign(.553,x)
            w,h=.394,.206
        elif i in (5,6):w,h=.252,1.93
        elif i in (1,4,7,10):
            sx,sy=math.copysign(1,x),math.copysign(1,y)
            p.put(joined(box(sx*.81,sy*.698,0,.38,.225,.076),box(sx*.72,sy*.776,0,.20,.448,.076)),'tin','pin'+n)
            continue
        else:x=math.copysign(.805,x);w,h=.39,.222
        p.put(box(x,y,0,w,h,.076),'tin','pin'+n)
def gull(p):
    mould(p,.115)
    # Three straight sections approximate the stamped leads. Keep the feet visible.
    for n,x,y in p.pins:
        if n=='33':
            p.put(box(0,0,0,4.31,8.12,.115),'tin','pin'+n)
            continue
        s=math.copysign(1,x)
        foot=box(s*3.788,y,0,.52,p.d,.14)
        leg=box(s*3.58,y,.06,.16,p.d,.602)
        root=box(s*3.334,y,.529,.59,p.d,.15)
        p.put(joined(foot,leg,root),'tin','pin'+n)
def dpak(p):
    p.put(box(.87,0,.31,p.x,p.y,p.z-.31,.25),'black')
    p.put(box(1.75,0,0,6,5.15,.31,.08),'tin','pin2')
    for n,x,y in p.pins:
        if n=='2':continue
        p.put(joined(box(-4.5,y,0,1.9,.8,.48),box(-3.68,y,.33,.53,.8,.99),box(-2.98,y,1,1.5,.8,.45)),'tin','pin'+n)
def tab(p):
    x,y,z=p.cx,2.4,p.stand
    p.put(box(x,y-.55,z,p.x,p.y-1.1,10.19,.26),'graphite')
    metal=box(x,y+(p.y-1.1)/2,z,p.x,1.1,p.z,.22)
    p.put(metal.cut(Part.makeCylinder(1.9,3,V(x,y,z+13.5),Y)),'tin')
    for n,lx,ly in p.pins:
        # Preserve both factory pin rows. Do not infer tab seating from the board data.
        base=box(lx,ly,-3.2,.76,.43,6.55)
        top=box(lx,.38,5.5,.76,.43,z-5.5)
        bridge=rectangle((lx,ly,3.08),(lx,.38,5.75),.76,.43)
        p.put(joined(base,bridge,top),'tin','pin'+n)
ACTIVE={'qfn':flat,'dfn':flat,'rpw':flat,'dap':gull,'dpak':dpak,'tab':tab}
def standing(p):
    # Midrange sections. Match the PCB row at 2.54 mm. Check worst-case diagonals separately.
    style=p.style
    rear,metal,hole,top,w,depth,neck,root,shank,tabw={
        'FQP':(2.4,1.3,3.6,2.8,10.,9.2,1.27,3.,.525,9.9),
        'L78':(2.56,1.275,3.8,2.8,10.2,9.1,1.42,3.715,.59,10.2),
        'NDE':(2.67,1.27,3.835,2.795,10.16,8.635,1.31,3.68,.465,10.16)
    }[style]
    a,b=p.cx,p.stand
    p.put(box(a,rear-(p.y+metal)/2,b,w,p.y-metal,depth,.22),'graphite')
    tab=box(a,rear-metal/2,b,tabw,metal,p.z,.10)
    bore=Part.makeCylinder(hole/2,metal+1,V(a,rear-metal-.5,b+p.z-top),Y)
    p.put(tab.cut(bore),'tin')
    for number,x,y in p.pins:
        tail=box(x,y,-2.95,p.d,shank,b-root+2.95)
        shoulder=box(x,y,b-root,neck,shank,root)
        p.put(joined(tail,shoulder),'tin','pin'+number)
ACTIVE.update(dict.fromkeys(['L78','FQP','NDE'],standing))
