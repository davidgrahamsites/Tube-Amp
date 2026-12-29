"""T05-G input, held rails, sensing, and digital supply sheets."""
def input_path(d):
    d.legend(19,34,'01    Isolated supply input')
    d.terminal('J2',24,54)
    d.s.flag('RAW',1,29,54)
    d.s.flag('GND',2,33,52)
    d.string('C30',49,84)
    d.legend(100,34,'02    Block reverse current')
    d.block('U5',136,63)
    d.string('R35',111,97)
    d.parallel('C33 C34',165,97)
    d.legend(216,34,'03    Local bridge rail')
    d.parallel('C31 C32',245,61)
    d.parallel('C27 C28',245,100)
    d.legend(19,127,'04    U5 enable divider')
    d.string('R30 R31 R32 R33 R34 R36 R37',46,146,25)
    d.note(19,168,'C21 and C24 complete the VP reservoir at U2. Keep the two 1 µF capacitors at U5.')
    d.note(19,175,'R34 feeds EN. R36 feeds OVLO. This divider cannot enforce the 15.75 V design ceiling. Keep startup and hot leakage open.')
    d.note(19,182,'U5 replaces D1. The test supply is external. Verify the input transient protection before use.')


def held(d):
    d.legend(18,34,'01    Feed VA independently of VP')
    d.string('D2',49,57)
    for j,c in enumerate('ABC'):
        d.string('RA'+c+'A RA'+c+'B',111,57+20*j,26)
    d.s.flag('VA',3,145,57)
    d.legend(185,34,'02    Hold the U1 supply')
    d.parallel('CAA CAB CAC CAD CAE',202,68)
    d.legend(18,118,'03    Release the midpoint clamp last')
    d.transistor('Q3',48,150)
    d.string('RSH',121,142)
    d.string('RSHD',121,161)
    d.transistor('Q2',199,150)
    d.note(18,185,'RSH pulls the clamp on. Q3 and Q11 must both conduct to turn Q2 off. The C2 discharge runs through RSHD.')
    d.note(18,192,'Do not count the five VA capacitors as part of the VP reservoir.')


def monitor(d):
    for i,(title,ref,r,bleed,cap)in enumerate([
         ('Bridge supply VP','U3','RUA3A RUA3B RUA3C RUA3D','RUB3','CU3'),
         ('Held supply VA','U4','RUA4A RUA4B RUA4C RUA4D','RUB4','CU4'),
         ('Input before U5','U7','RH7A RH7B RH7C RH7D RH7E','RB7','CX7')]):
        y=48+48*i
        d.legend(18,y-17,'0'+str(i+1)+'    '+title)
        d.string(r+' '+bleed,39,y,20)
        d.block(ref,200,y)
        d.string(cap,276,y)
    d.string('RRUN',45,189)
    d.string('CRUN',122,189)
    d.note(170,187,'OUTA is open drain. A low output removes RUN.')
    d.note(170,194,'OUTB is unused. INB− is grounded.')


def leds(d):
    d.legend(18,34,'01    Set the current through U10')
    d.block('U10',48,66)
    d.string('RS10A RS10C',117,59,23)
    d.note(170,60,'SET   33 kΩ + 5.1 kΩ = 38.1 kΩ')
    d.parallel('RO10A RO10B RS10B RS10D',101,93)
    d.note(193,94,'OUT   Four 267 Ω resistors in parallel give 66.75 Ω.')
    d.legend(18,121,'02    Keep the series limit in each of four parallel paths')
    for j in range(1,5):d.string(f'RL{j}A RL{j}B',43,127+15*j,28)
    d.legend(170,121,'03    Switch the common LED return')
    d.transistor('Q1',214,155)
    d.note(170,183,'U10 tab and pin 2 carry IOUT. Keep ISET away from the switching bridge.')
    d.note(170,190,'The separate SINK_D path through Q6 provides the second stop.')


def gates(d):
    for index,(n,label) in enumerate([(6,'Series return'),(7,'K3 and K4 bypass A'),(8,'K3 and K4 bypass B'),(11,'Clamp release')]):
        x=42+148*(index%2)
        y=49+80*(index//2)
        d.legend(x-22,y-17,f'0{index+1}    '+label)
        d.string('RG'+str(n),x,y)
        d.transistor('Q'+str(n),x+74,y)
        d.parallel(' '.join(k+str(n)+p for p in 'AB' for k in ('RG','CG')),x,y+31)
    d.note(20,193,'Each gate has two independent bias paths. The capacitors slow charge injection and delay turnoff.')


def v3(d):
    d.legend(18,35,'01    Limit the regulator input current')
    d.string('RF12',41,60)
    d.s.flag('IN3',4,49,60)
    d.string('CI12',41,86)
    d.block('U12',118,68)
    d.legend(180,35,'02    Store charge on V3')
    d.parallel('CO12A CO12B CO12C',212,67)
    d.string('RB12A RB12B',212,103,25)
    d.note(18,127,'Use TPS70933DBVR only. Leave pins 3 and 4 open for this option. Check the suffix before changing U12.')
    d.note(18,135,'Check the regulator startup while VP rises. RF12 limits the current available for a cold start.')
    d.note(18,143,'Keep the sensor pull-ups and the seven reset connections on V3.')
