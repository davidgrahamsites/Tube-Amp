"""Connector housings and contact approximations. Mating halves are out of scope."""
from solids import V,Part,box,post,joined
def socket(p):
    x,y=p.cx,p.cy
    w,d=p.x,p.y
    core=box(x,y,.32,w,d,4.98,.26).cut(box(x,y,.1,4.4,d-2.8,5.6))
    core=core.cut(post(x,y+d*.5,0,2,6))
    for n,lx,ly in p.pins:
        core=core.cut(post(lx,ly,4.96,1.53,.6))
        p.put(box(lx,ly,-3.2,.7,.22,3.52),'tin','pin'+n)
        p.put(post(lx,ly,4.96,1.48,.34),'gold')
        # Formed gull wings illustrate removable IC leads. Check the actual DIP stack.
        side=1 if lx>x else -1
        p.put(joined(box(lx,ly,5.3,.25,.5,2.88),box(lx-side*.52,ly,7.93,1.04,.5,.25)),'tin')
    p.put(core,'graphite')
    lid=box(x,y,6.35,6.4,d-.42,p.z-6.35,.35)
    lid=lid.cut(post(x,y+d*.5-.25,p.z-.63,2.25,.85))
    p.put(lid,'black')
    p.put(post(x-1.93,y+d*.5-1.57,p.z-.001,.8,.013),'steel')
def relay(p):
    x,y=p.cx,p.cy
    p.put(box(x,y,0,p.x-.22,p.y-.22,.48,.1),'graphite')
    p.put(box(x,y,.48,p.x,p.y,p.z-.48,.28),'cotton')
    p.put(post(x-3,y+8,p.z,.95,.016),'graphite')
    for n,lx,ly in p.pins:p.put(box(lx,ly,-3.35,.3,.5,3.35),'tin','pin'+n)
def micro(p):
    x,y=p.cx,2.47-p.y/2
    base=box(x,y,0,p.x,p.y,p.z,.18)
    for n,lx,ly in p.pins:
        pocket=box(lx,ly,1.28,2.61,2.57,9,.16)
        base=base.cut(pocket)
        p.put(box(lx,ly,-3.18,.64,.64,3.18),'tin','pin'+n)
        p.put(box(lx,ly,1.28,.64,.64,6.22,.07),'gold')
    for lx in (-3,6):
        p.put(post(lx,-3.94,-1.88,.86,1.88),'graphite','locator')
    p.put(base,'black')
    p.put(box(x,3.17,6.51,3,1.4,1.64,.13),'graphite')
def terminal(p):
    x,y=p.cx,0
    if p.style=='phoenix':
        y=p.cy
        # Front entry runs along the long axis. Show both sockets and four board pins per pole.
        body=box(x,y,0,p.x,p.y,p.z,.53)
        for lx in [0,10.16]:
            body=body.cut(box(lx,y-10,12.2,8.86,16.3,8.9,.4))
            p.put(box(lx,y-7.16,16,3.7,10.62,1.75,.15),'tin')
        p.put(body,'teal')
        for n,lx,ly in p.pins:p.put(box(lx,ly,-3.6,p.d,p.d,3.6),'tin','pin'+n)
        return
    # Approximate polarizing walls. Keep post section, pitch and wall envelope independent.
    h=3 if p.style=='vh' else 2.5
    col='cotton'
    p.put(box(x,y,0,p.x,p.y,h,.19),col)
    p.put(box(x,y+p.y*.5-.61,h,p.x,1.22,p.z-h,.13),col)
    p.put(box(x,y+p.y*.5-1.65,p.z-2.32,p.x*.84,.86,1.46,.08),col)
    if p.style=='vh':
        for s in (1,-1):p.put(box(x+s*(p.x-.74)*.5,y-.61,h,.74,p.y-1.22,2.7,.1),col)
    for n,lx,ly in p.pins:
        p.put(box(lx,ly,-3.5,p.d,p.d,3.5),'tin','pin'+n)
        p.put(box(lx,ly,h,p.d,p.d,p.z-h-.46,.07),'tin')
def trim(p):
    x,y,z=-4.445,0,p.stand
    p.put(box(x,y,z,p.x,p.y,10.03,.19),'blue')
    a=x+3.43
    p.put(post(a,0,z+10.03,2.51,.26),'steel')
    head=post(a,0,z+10.29,2.19,.76)
    p.put(head.cut(box(a,0,z+10.67,2.51,.56,.52)),'gold')
    for n,lx,ly in p.pins:
        ex=x+(2-int(n))*p.pitch
        p.wire(n,[(lx,ly,-2.6),(lx,ly,1.12),(ex,ly,z-1.02),(ex,ly,z)],.58)
        p.put(post(lx,ly,.21,1,.42).cut(post(lx,ly,.1,p.d,.8)),'navy')
CONNECT={'socket':socket,'relay':relay,'micro':micro,'vh':terminal,'kk':terminal,'phoenix':terminal,'trim':trim}
def trimpot(p):
    x=p.cx
    # 3296W. The case is supported by four feet. All three pins are in line.
    for ix in [-1,1]:
        for iy in [-1,1]:
            p.put(box(x+ix*(p.x-.9)/2,iy*(p.y-.8)/2,0,.9,.8,.38,.05),'blue')
    p.put(box(x,0,.38,p.x,p.y,9.65,.19),'blue')
    a=x+p.x/2-1.27
    b=1.27-p.y/2
    p.put(post(a,b,10.03,2.19,.76),'steel')
    head=post(a,b,10.79,2.19,.76)
    p.put(head.cut(box(a,b,10.79,2.51,.56,.91)),'gold')
    for n,lx,ly in p.pins:
        p.put(post(lx,ly,-2.95,p.d,3.33),'tin','pin'+n)
CONNECT['trimW']=trimpot
