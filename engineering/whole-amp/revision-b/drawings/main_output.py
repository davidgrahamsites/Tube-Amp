"""Main output. Separate the long-tail pair, the output couplers and the fixed feedback path."""
from main_input import pad,plate
from archive import heading


def inverter(s):
    heading(s,14,25,'V4    /    Phase inverter grid returns and common cathodes')
    s.part('R24',42,67)
    s.part('C19',63,52,horizontal=True)
    s.end('MIX_OUT','C19.1','L',29)
    s.net('MIX_OUT',(42,52),'R24.1')
    s.rail('GND','R24.2',length=10)
    s.part('R25',87,69)
    s.part('R26',118,69)
    s.part('R27',153,69)
    s.part('C20',182,69)
    s.net('PI_G1','C19.2',(87,52),'R25.1')
    s.net('PI_G1',(87,52),(87,40),pad(s,38,105,40))
    s.end('PI_G1',(87,40),'L',5)
    s.net('PI_K',pad(s,40,133,52),(118,52),'R26.1')
    s.end('PI_K',(118,52),'L',5)
    s.net('PI_G2','R27.1',(153,52),(182,52),'C20.1')
    s.net('PI_G2',(182,52),pad(s,39,206,52))
    s.rail('PI_G2',(158,52),True,11)
    s.net('PI_TAIL_TOP','R25.2',(87,85),(153,85),'R27.2')
    s.net('PI_TAIL_TOP','R26.2',(118,85))
    s.end('PI_TAIL_TOP',(87,85),'L',5)
    s.part('R28',132,99)
    s.part('R32',86,115)
    s.net('PI_TAIL_TOP',(132,85),'R28.1')
    s.net('NFB_NODE','C20.2',(182,109),(86,109),'R32.1')
    s.net('NFB_NODE',(132,109),'R28.2')
    s.end('NFB_NODE',(86,109),'L',10)
    s.rail('GND','R32.2',length=5)
    s.text(14,136,'[SPEC] Use the same feedback node for C20, R28, R32 and R31.')
    s.text(14,144,'Follow NFB_NODE to the fixed tap and the presence network.')


def grids(s):
    heading(s,14,25,'V4    /    Differential plate capacitor, drive coupling and bias')
    s.part('C22',114,66,horizontal=True)
    for i in range(2):
        x=(76,152)[i]
        r='R'+str(29+i)
        cap='C'+str(23+i)
        grid='R'+str(33+i)
        name='PI_P'+str(1+i)
        n='GRID_'+'AB'[i]+'_FEED'
        s.part(r,x,49)
        s.rail('B_PRE',r+'.1',True,9)
        s.part(cap,x,82)
        s.net(name,r+'.2',cap+'.1')
        s.net(name,(x,66),'C22.'+str(1+i))
        s.rail(name,(x+(15 if not i else -15),66),True,10,bool(i))
        s.net(name,(x,61),pad(s,41+i,198 if i else 28,61,not i))
        s.part(grid,x,110)
        s.net(n,cap+'.2',grid+'.1')
        s.net(n,(x,95),pad(s,33+i,198 if i else 28,95,not i))
        s.end(n,(x,99),'R' if i==0 else 'L',8)
    s.net('BIAS_OUT','R33.2',(76,123),(152,123),'R34.2')
    s.net('BIAS_OUT',(76,123),pad(s,2,28,123,True))
    s.end('BIAS_OUT',(152,123),length=9)
    s.text(14,137,'[SPEC] Follow both grid feeds through the socket resistors.')
    s.text(14,145,'[HOLD] Check loss of bias and leakage in C23 and C24 before release.')


def feedback(s):
    heading(s,14,25,'Fixed secondary tap    /    Keep the feedback pickoff ahead of the selector')
    s.part('C150',98,40,horizontal=True)
    s.part('R31',98,61,horizontal=True)
    s.net('OT_4',pad(s,37,21,61,True),'R31.1')
    s.net('OT_4','C150.1',(73,40),(73,61))
    s.end('OT_4',(73,40),'L',15)
    s.net('NFB_NODE','C150.2',(128,40),(128,61),'R31.2')
    s.end('NFB_NODE',(128,61),length=15)
    s.part('R151',45,81)
    s.part('C151',45,106)
    s.net('OT_4',(45,61),'R151.1')
    s.net('DAMP','R151.2','C151.1')
    s.end('DAMP',(45,94),length=7)
    s.rail('GND','C151.2',length=8)
    s.part('C21',128,86,horizontal=True)
    s.part('R150',167,86,horizontal=True)
    s.end('NFB_NODE','C21.1','L',19)
    s.net('PRES_STOP','C21.2','R150.1')
    s.rail('PRES_STOP',(143,86),False,7)
    s.net('PRES_TOP','R150.2',pad(s,43,208,86))
    s.rail('PRES_TOP',(183,86),False,7)
    s.text(80,109,'[TARGET] Keep RV9 and its full shaft travel. Check the two end stops.')
    s.text(80,117,'[TBD-MEASURE] Check polarity and ringing with the actual load and cable.')
    s.text(14,135,'[HOLD] Confirm R151 heat and C151 ripple before choosing either part.')
    s.text(14,143,'Recheck the feedback network with the transformer and harness installed.')


def mounts(s):
    heading(s,14,26,'Support    /    Keep all four mounting holes out of the signal path')
    for i in range(4):
        x=36+49*i
        s.part('H'+str(i+1),x,53,legend=(x,61,''))
    s.text(14,87,'[HOLD] The holes carry no electrical connection. Check fasteners, spacers and insulation on the actual chassis.')
    s.text(14,96,'Verify each mounting point with the driver, the wire bundle and the fitted parts in place.')
    s.text(14,105,'Keep layout paused. This drawing does not assign a position or approve any old hole.')
