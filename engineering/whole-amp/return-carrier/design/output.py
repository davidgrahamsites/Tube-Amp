"""Native T05 switched loop and supply sheets. Axes use the KiCad drawing helper grid."""
from plates import pin
from parts import TOP,G


def output(s):
    s.text(16,25,'01    Leave the right outputs unloaded.',1.44,True)
    s.text(115,25,'02    Keep both active outputs floating.',1.44,True)
    s.part('U2',76,70,unit=2,legend=(66,30,'left'))
    for i,x,y,a,b,p,q in [
        (13,114,41,'BSPL','OUTPL',24,23),(14,114,77,'BSNL','OUTNL',20,21),
        (15,39,44,'BSPR','OUTPR',30,29),(16,39,79,'BSNR','OUTNR',26,27)]:
        r='C'+str(i)
        z=y+14
        s.part(r,x,y+7,legend=(x+3,y+6,'left'))
        s.net(a,'U2.'+str(p),(x,y),r+'.1')
        s.net(b,r+'.2',(x,z),'U2.'+str(q))
        if x<50:
            s.label(a,(43,y))
            s.label(b,(43,z))
        else:
            s.label(a,(97,y))
            s.label(b,(97,z))
    s.part('J3',202,72,legend=(201,65,''))
    for j,y,name,leg in [(1,55,'OUTPL','LO_P'),(2,91,'OUTNL','LO_N')]:
        ref='L'+str(j)
        c='C'+str(16+j)
        s.part(ref,138,y,horizontal=True)
        s.part(c,164,y+10)
        s.net(name,(114,y),ref+'.1')
        s.net(leg,ref+'.2',(186,y),(186,70+2*j),'J3.'+str(j))
        s.label(leg,(146,y))
        s.net(leg,(164,y),c+'.1')
        s.rail(G,c+'.2',length=4)
    s.text(16,107,'Keep OUTPR and OUTNR separate.')
    s.text(16,112,'Each has one bootstrap only.')
    s.text(108,117,'[SPEC] Connect each bootstrap before the choke. Use the TI EVM pairs.')
    s.text(16,125,'[TARGET] Minimize both current loops. Use the inner ground plane for capacitor returns.')
    s.text(16,132,'[TBD-MEASURE] Check each 680 nF part at bias and full ripple. Verify both chokes.')
    s.text(16,139,'J3 carries the low winding only. Neither pin is a ground connection.')


def supply(s):
    s.text(16,24,'01    Bring in the isolated bench supply.',1.44,True)
    s.part('J2',21,35,flip=True,legend=(21,43,''))
    s.net(TOP,'J2.1',(32,35),(32,41))
    s.label(TOP,(32,41))
    s.net(G,'J2.2',(28,33),(28,30),(42,30))
    s.label(G,(42,30))
    s.flag(TOP,1,32,35)
    s.flag(G,2,39,30)
    s.text(151,25,'02    Keep both supply loops local.',1.44,True)
    s.part('U2',114,75,unit=3,legend=(103,38,'left'))
    for j,sign,net_a,net_b,ground in [(19,-1,'18','19','22'),(22,1,'31','32','28')]:
        left=sign==-1
        root=114+sign*22
        a,b,c=(114+sign*q for q in (41,60,79))
        s.net(TOP,'U2.'+net_b,(root,61),(root,55),'U2.'+net_a)
        s.net(TOP,(root,55),(c,55))
        s.net(G,'U2.'+ground,(c,72))
        for x,k in [(a,j),(b,j+1),(c,j+2)]:
            r='C'+str(k)
            s.part(r,x,64)
            s.net(TOP,r+'.1',(x,55))
            s.net(G,r+'.2',(x,72))
        s.label(TOP,(c,55),'L'if left else 'R')
        s.label(G,(c,72),'L'if left else 'R')
    # AVCC uses its own local pair. All grounds share one physical reference.
    s.net(TOP,'U2.17',(54,86))
    s.net(G,'U2.9',(54,98))
    for r,x in [('C25',85),('C26',64)]:
        s.part(r,x,92)
        s.net(TOP,r+'.1',(x,86))
        s.net(G,r+'.2',(x,98))
    s.label(TOP,(54,86),'L')
    s.label(G,(54,98),'L')
    s.net(G,'U2.25',(149,86),(149,98),'U2.33')
    s.label(G,(149,98))
    s.text(157,88,'Bond pin 33 to the ground plane.')
    s.text(157,93,'Keep the center mask window.')
    s.text(16,111,'03    Keep all four mounting holes free of copper.',1.44,True)
    for i in range(4):
        s.part('H'+str(i+1),23+i*20,121)
    s.text(16,132,'[TARGET] Place the 100 nF and 820 pF pairs at the PVCC pins.')
    s.text(16,138,'[TARGET] Keep the power pad and the bypass returns on the same reference.')
    s.text(16,144,'[TBD-MEASURE] Verify input current, surge and cooling. Keep all power off.')
