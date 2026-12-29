"""Escape fine-pitch controller pins inside their bodies. Use through vias in two staggered columns."""
from board_model_g import pads
TSSOP=(11,17,18,19,20,21,22,26,27,28)
RESET=(13,14,15,16,23,24,25)


def lower_clearance(p):
    for i in TSSOP:
        x,y,a=p.top['U'+str(i)]
        assert a==0
        yield 'B',(x-2.08,y-2.47,x+2.08,y+2.47)


def special(c):
    for i in RESET:
        a='U'+str(i)
        c.path('V3',.29,a+'.5',a+'.6')
    c.jog('V3',.29,'U23.6',c.via('V3',9.,18.3))
    c.path('FAULTZ',.23,'U2.3',c.via('FAULTZ',55.3,28.425))
    c.jog('FAULTZ',.23,'R9.2',(55.3,28.425),layer=7)


def breakouts(c):
    special(c)
    for i in TSSOP:
        r='U'+str(i)
        x,y,a=c.positions[r]
        assert not a
        for pin,u,v,w,h,*_ in pads(c.positions[r],c.p.shapes[r]):
            name=c.p.rows[r]['pins'][pin]
            if not name or name in ('V3','VP','GND'):continue
            j=round((v-y)/.65)
            assert -3<=j<=3 and h==.4
            # Outer row ends can leave on the unrestricted side of the IC.
            if abs(j)==3 and i!=11:continue
            left=u<x
            end=round(x+(-1 if left else 1)*(.50 if j%2==0 else 1.60),1)
            line=round(v+1.e-7,1)
            assert abs(v-line)<.051
            c.path(name,.20,(u,line),c.via(name,end,line))
            c.ends[r+'.'+pin]=[end,line]
