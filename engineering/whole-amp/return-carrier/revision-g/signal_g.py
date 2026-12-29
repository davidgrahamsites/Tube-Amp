"""Electrical pages from J1 through J3. Draw the signal and return legs as separate paths."""
from unittest.mock import patch
import output,plates

def filter_(d):
    s=d.s
    net,label,text=s.net,s.label,s.text
    def signals(name,*p):
        if name=='ACIN':
            assert p==('C1.2','R3.1')
            net('ACIN','C1.2',(54,58),(54,52))
            net('AC_ON',(60,64),(60,58),'R3.1')
            label('AC_ON',(60,64),'R')
        elif name=='MID_RAW' and 'U1.5'in p:
            s.part('R17',55,110,horizontal=True)
            net('MID_RAW',p[0],'R17.1')
            net('BIAS5','R17.2','U1.5')
            label('BIAS5',(59,110))
        else:net(name,*p)
    def names(name,site,*args,**kwargs):
        if name=='ACIN':label('ACIN',(54,52),'L')
        else:label(name,site,*args,**kwargs)
    def notes(x,y,txt,*a):
        if y==143:txt='K2 separates ACIN from AC_ON. K1 separates the J7 bias feed from BIAS_ON. Follow both contacts on the next sheet.'
        text(x,y,txt,*a)
    def bias(name,p,**kwargs):
        assert p=='R1.1'
        d.rail('R1',1,93)
    with patch.object(plates,'TOP','VA'),patch.multiple(s,net=signals,label=names,text=notes,rail=bias):
        plates.filter_page(s)
    d.note(16,150,'Fit C6 and C9 after checking R3 through R6 and both installed capacitor groups.')

def contacts(d):
    for i,(title,r) in enumerate([('Bias enable','K1'),('Input isolation','K2'),('Positive leg','K3'),('Negative leg','K4')]):
        x=48+75*i
        d.legend(x-27,34,'0'+str(i+1)+'    '+title)
        d.block(r,x,57)
        d.string('R'+r,x,85)
    d.terminal('J7',27,119)
    d.string('RAC',121,119)
    d.transistor('Q4',198,121)
    d.transistor('Q5',271,121)
    d.string('RPU4',198,153)
    d.string('RPU5',271,153)
    d.note(20,176,'K1 and K2 use AQY212GS. K3 and K4 use AQY221N2SX. Both switches on the bridge side must match before PLAY.')
    d.note(20,184,'The LEDs form a series string. Q4 or Q5 bypasses the last two LEDs. J7 is an external bias contact.')
    d.note(20,192,'Leave the external contacts disconnected. The startup and loss conditions remain under review.')

def coupling(d):
    d.legend(18,32,'01    Isolate the positive and negative paths separately')
    for y,string,key in [(53,'C10 R18','P'),(87,'C11 R19','N')]:
        d.string(string,51,y,31)
        d.string('RB_AC_'+key,144,y)
        d.string('RB_LIN'+key,204,y)
        d.string('CP_LIN'+key,272,y)
    d.legend(18,118,'02    Bias both sides of the open contacts from PARK')
    d.string('RPARKA RPARKB',46,143,27)
    d.parallel('RPKA RPKB',134,144)
    d.group('REQO REQM',239,138,17)
    d.note(18,178,'Follow PRE_LINP and PRE_LINN to K3 and K4. The paired 499 Ω resistors limit current during contact movement.')
    d.note(18,186,'The shunt capacitors add to the input load. Check both fitted bands before accepting this circuit.')

def bridge(d):
    s=d.s
    s.part('U2',104,75,unit=1,legend=(104,31,''))
    for n in (10,11,2,12,3):d.tag('U2',n,'L')
    for n in (4,5,1,6,7,8,13,14,15):d.tag('U2',n)
    d.legend(18,34,'01    Control monitor points')
    for n,y in [(4,55),(5,76),(6,97)]:d.probe('TP'+str(n),37,y)
    d.legend(158,34,'02    Control dividers and external clamps')
    for i,(leg,clamp) in enumerate([('R8 R16','DCL1'),('R11 R12 R12X','DCL2'),('R14 R15 R15X','DCL12')]):
        y=55+37*i
        d.string(leg,180,y,25)
        d.block(clamp,283,y)
    d.string('R9',180,162)
    d.string('C12',47,142)
    d.string('R7',106,142)
    d.note(18,182,'Use the left BTL pair. RINP and RINN are grounded at pins 4 and 5. SYNC stays open in master mode.')
    d.note(18,190,'Read FAULTZ independently of SDZ. No short links between MUTE and the sequence controls are fitted.')

def legs(d):
    output.output(d.s)

def bridge_supply(d):
    s=d.s
    s.part('U2',114,75,unit=3,legend=(103,38,'left'))
    d.legend(16,27,'01    Keep both bypass banks local to U2')
    for j,sign,a,b,ground in [(19,-1,'18','19','22'),(22,1,'31','32','28')]:
        root=114+sign*22
        first,mid,end=(114+sign*q for q in (41,60,79))
        s.net('VP','U2.'+b,(root,61),(root,55),'U2.'+a)
        s.net('VP',(root,55),(end,55))
        s.net('GND','U2.'+ground,(end,72))
        for x,k in [(first,j),(mid,j+1),(end,j+2)]:
            r='C'+str(k)
            s.part(r,x,64)
            s.net('VP',r+'.1',(x,55))
            s.net('GND',r+'.2',(x,72))
        for n,y in [('VP',55),('GND',72)]:s.label(n,(end,y),'L'if sign==-1 else 'R')
    s.net('VP','U2.17',(54,86))
    s.net('GND','U2.9',(54,98))
    for r,x in [('C25',85),('C26',64)]:
        s.part(r,x,92)
        s.net('VP',r+'.1',(x,86))
        s.net('GND',r+'.2',(x,98))
    s.label('VP',(54,86),'L')
    s.label('GND',(54,98),'L')
    s.net('GND','U2.25',(149,86),(149,98),'U2.33')
    s.label('GND',(149,98))
    d.note(157,88,'Bond pin 33 to the ground plane.')
    d.note(157,93,'Keep the center mask window.')
    d.legend(16,113,'02    Keep all four mounting holes clear of copper')
    for i in range(4):s.part('H'+str(i+1),23+i*20,125)
    d.note(16,139,'C21 and C24 work with C27 and C28 at the active feed. Check the VP loss signal and the disabled right channel.')
    d.note(16,147,'Keep C25 at 100 nF. Check pad heat and lead spacing before use.')
