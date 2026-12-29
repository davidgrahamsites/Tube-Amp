"""Panel-side geometry. The mounting plane is Z zero. Terminals face negative Z."""
from forms import *
def cliff(p,d):
    # Front face and two separate jack support ribs.
    shell=ring(0,0,0,11.11,6.4,8.2)
    p.put(shell,'graphite')
    p.put(ring(0,0,-25.3,9.4,6.4,2.5),'ink')
    core=box(0,-5.65,-22.8,16.5,4.5,22.8,.3)
    for depth in [-22.8,-15.1,-8.75,-2.2]:
        bar=box(0,-.3,depth,16.5,15.2,2.2,.5)
        core=joined(core,bar)
    core=core.cut(post(0,0,-24,6.4,26))
    cap=ring(0,0,-2.2,15.2,6.4,2.2)
    core=joined(core,cap,box(0,-6.3,-2.2,20.1,2.5,2.2,.12))
    p.put(core,'ink')
    count=d['lugs']
    for direction in ([1,-1]if count==4 else [1]):
        for z in ([-17.5,-11.15,-4.8] if count==3 else [-17.5,-4.8]):
            x=direction*8.45
            tab=box(x,-7.85,z-2.3,.4,15.7,4.6,.16)
            slot=Part.makeCylinder(1.12,2,V(x-1,-13,z),X)
            slot2=Part.makeCylinder(1.12,2,V(x-1,-11,z),X)
            slot=joined(slot,slot2,box(x,-12,z-1.12,.6,2,2.24))
            p.put(tab.cut(slot),'tin','lug')
    return {}
def switch(p,d):
    # FB15ANEP4-FA has EP turret terminals. Use the FB15ANEP2-FA outline in the family sheet.
    p.put(post(0,0,-8.7,7,8.7),'steel')
    p.put(post(0,0,-11.8,5,3.1),'phenolic')
    for x in (-1.27,1.27):
        p.put(post(x,0,-14.5,.8,2.7),'brass','turret')
    p.put(post(0,0,0,5,4),'tin')
    p.put(post(0,0,4,2.8,.9),'cotton')
    p.put(spindle(0,0,4.9,5.1,5,.22),'black')
    return {}
def inlet(p,d):
    back=roundxy(0,0,-18.1,27.5,19.5,18.1,2.7)
    face=roundxy(0,0,0,48,23,2.5,3)
    c=joined(back,face)
    for x in [-20,20]:
        c=c.cut(post(x,0,-.1,3.5,3)).cut(Part.makeCone(1.75,3.15,1.4,V(x,0,1.1)))
    plane=[(-12,-7.9),(12,-7.9),(12,3.5),(7.5,8.25),(-7.5,8.25),(-12,3.5)]
    plug=Part.Face(Part.makePolygon([V(x,y,-15)for x,y in [*plane,plane[0]]])).extrude(V(0,0,19))
    p.put(c.cut(plug),'black')
    for x,y in [(-7,-2.7),(0,3.4),(7,-2.7)]:
        p.put(box(x,y,-15,2,4,13 if x==0 else 11,.55),'tin','contact')
        p.put(box(x,y,-23.5,.8,6.3,5.4,.16),'tin','blade')
    return dict(datums=[[x,0,0]for x in (-20,20)],probe=1.6)
def selector(p,d):
    p.put(post(0,0,-14.5,20,14.5),'graphite')
    p.put(post(0,0,-18,21,3.5),'phenolic')
    p.put(ring(0,0,0,24.5,18.5,1.8),'black')
    p.put(post(0,0,0,18.5,1.53),'ink')
    p.put(post(0,0,1.53,12,2.6).cut(box(0,0,2.8,10,2,2)),'brass')
    for i in (0,90,180,270):
        p.put(radial(box(0,0,-23,2.72,.8,5),7,i),'brass','contact')
    return {}
def fuse(p,d):
    p.put(post(0,0,-43,18.5,43),'ink')
    p.put(post(0,0,0,22,4),'black')
    p.put(post(0,0,4,17.6,6).cut(box(0,0,8,14,2.2,3)),'graphite')
    for sign in [-1,1]:
        p.put(box(sign*5.4,0,-53,.8,6.3,10,.2),'tin','terminal')
    return {}
def knob(p,d):
    # Use a 6.4 mm study bore. This does not confirm the actual bore depth or set-screw position.
    shell=Part.makeCone(13,10.25,10,V(0,0,0))
    shell=joined(shell,spindle(0,0,10,20.5,6.34,.65))
    shell=shell.cut(post(0,0,-.1,6.4,13.1))
    for i in range(36):
        x,y=cart(10.32,i*10)
        shell=shell.cut(post(x,y,10.17,.73,5.32))
    p.put(shell,'graphite')
    p.put(post(0,0,16.34,17.5,.14),'ink')
    p.put(box(0,5.25,16.48,1.,6.3,.02),'cotton')
    return {}
PANEL=dict(cliff=cliff,push=switch,inlet=inlet,s3=selector,ful=fuse,knob=knob)
def schedule(d):
    f='Panel seat'
    result=[]
    for k,part,ref,title,n in [('1130','CL1130A','J3 J5','Send and output jacks',2),('1160','CL1160A','J1 J4','Input and return jacks',4),('1200','CL1200','J2','Footswitch jack',3)]:
        result.append(d('CL'+k,ref,'Cliff '+part,title,'cliff','cl'+k,[20.1,23,33.5],'The barrel projects 8.2 mm. The rear boss projects 2.5 mm beyond the 22.8 mm molded body. The lug rows use 12.7 mm between end positions. Check plug travel, switching and tool clearance. Nut and washer omitted.',datum=f,lugs=n))
    return result+[
        d('SW','SW1 SW2','NKK FB15ANEP4-FA','Momentary switches','push','FB',[7,7,24.4],'The catalog family view shows FB15ANEP2-FA. Check the selected gold contact option, mounting stack and keyway.',page=4,basis='Family',datum=f),
        d('S3','S3','SCHURTER 0033.4032','Speaker selector','s3','S3',[24.5,24.5,23],'Use the 4, 8 and 16 ohm face variant. The four lugs and shaft projection are illustrative. Confirm the anti-rotation detail and detents. The model assigns no electrical pins.',page=2,basis='Family',datum=f),
        d('IEC','IEC','SCHURTER 6100.3300','AC inlet','inlet','6100',[48,23,23.5],'Use the 40 mm hole pitch and 23.5 mm rear quick-connect length as a clearance reference. The cavity and contacts show the form only. Check terminals, cover and mains insulation separately.',page=3,datum=f),
        d('FUL','LineA LineB','0031.2308 and 0031.2323','Fuse holder study','ful','FUL',[22,22,63],'Use the family outline and 63 mm length. The cap, terminals and rear boss are simplified. Check the fuse length and actual holder. Keep the cap removable.',page=2,basis='Family',datum=f),
        d('KNOB','RV1 RV2 RV3 RV4 RV5 RV6 RV7 RV8 RV9 RV602','Mable MAKP0437S','Control knob','knob','knob',[26,26,16.5],'Use catalog diameter and height. Check the 6.4 mm trial bore against the selected shaft, recess, set screw and pointer. The P1 study uses a 6 mm shaft.',basis='Catalog',datum='Skirt')]
