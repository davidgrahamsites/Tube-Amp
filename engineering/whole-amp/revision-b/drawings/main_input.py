"""Functional Main pages. Draw the two switch poles and identify every external wire."""
from archive import pinout,heading,diode


def pad(s,n,x,y,source=False):
    ref=f'JM{n:03}'
    pinout(s,ref,x,y,source,(x,y-6,''))
    return ref+'.1'


def switch(s,k,y):
    s.part(f'K{k}',96,y,legend=(115,y-2,'left'))
    d='D33'+str(k)
    diode(s,d,60,y)
    for a,b,net,z in [(1,1,'+12V',y-9),(2,16,'COIL_CH',y+15)]:
        s.net(net,d+'.'+str(a),(60,z),(88,z),f'K{k}.{b}')
        s.end(net,(60,z),'L',7)
    for pin,x,height in [(6,94,14),(8,98,21),(11,102,21),(9,106,14)]:
        y0=y-height
        end=86 if pin in (6,8) else x+13
        name=s.parts[f'K{k}']['pins'][str(pin)]
        s.net(name,f'K{k}.{pin}',(x,y0),(end,y0))
        s.node(name,end,y0,'L' if x<100 else 'R')
    name=s.parts[f'K{k}']['pins']['13']
    s.net(name,f'K{k}.13',(104,y+14))
    s.end(name,(104,y+14),length=12)


def select(s):
    heading(s,14,23,'K1    /    Input and quiet channel')
    switch(s,1,51)
    s.part('R1',59,76,horizontal=True)
    s.net('INPUT',pad(s,35,21,76,True),'R1.1')
    s.rail('INPUT',(36,76),True,6)
    s.net('INPUT_STOP','R1.2',(96,76),'K1.4')
    s.rail('INPUT_STOP',(73,76),False,4)
    heading(s,14,89,'K2    /    Separate SEND and RETURN normal')
    switch(s,2,111)
    s.rail('PEDAL_SEND','K2.4',length=15,left=True)
    for n,y in [(1,43),(14,62)]:
        p=pad(s,n,166,y,True)
        s.end(s.parts[p[:-2]]['value'],p,length=12)
    s.text(149,86,'[SPEC] Read both relays with power off.',1.46,True)
    s.text(149,94,'Check 4 to 6 and 13 to 11 for continuity.')
    s.text(149,101,'Energized contacts are 4 to 8 and 13 to 9.')
    s.text(149,108,'Check D333 on the same coil pair.')
    s.text(149,115,'[TBD-MEASURE] Check release and bounce.')
    s.text(14,143,'[HOLD] Confirm K1 and K2 timing under mute. The plain catch diodes affect both coils.')


def cathode(s,ref,bypass,padno,x,y):
    p=pad(s,padno,x-22,y,True)
    r='R'+str(ref)
    cap='C'+str(bypass)
    s.part(r,x,y+11)
    s.part(cap,x+20,y+11)
    net=s.parts[r]['pins']['1']
    s.net(net,p,(x+20,y),cap+'.1')
    s.rail(net,(x-12,y),True,6)
    s.net(net,(x,y),r+'.1')
    s.net('GND',r+'.2',(x,y+22),(x+20,y+22),cap+'.2')
    s.end('GND',(x+20,y+22),length=5)


def plate(s,ref,padno,x,y):
    name='R'+str(ref)
    s.part(name,x,y-12)
    a,b=[s.parts[name]['pins'][str(i)] for i in (1,2)]
    s.rail(a,name+'.1',True,7)
    s.net(b,name+'.2',(x,y),pad(s,padno,x+29,y))
    s.rail(b,(x+16,y),False,6)
    return b


def gate(s,r,padno,x,y):
    ref='R'+str(r)
    s.part(ref,x,y+11)
    name=s.parts[ref]['pins']['1']
    s.net(name,pad(s,padno,x-22,y,True),(x,y),ref+'.1')
    s.end(name,(x,y),length=7)
    s.rail('GND',ref+'.2',length=8)


def clean(s):
    heading(s,14,24,'V1    /    Grid, plate and cathode wiring at the socket')
    gate(s,2,8,45,42)
    s.end('CL_G2',pad(s,7,22,89,True),length=12)
    cathode(s,3,1,9,112,42)
    cathode(s,8,5,10,112,89)
    s.end('B_EARLY',pad(s,3,22,114,True),length=12)
    plate(s,4,11,170,57)
    plate(s,7,12,170,106)
    s.text(14,133,'[SPEC] CL_P1 feeds C120. CL_P2 feeds C6. Check both grid returns with K1 released.')
    s.text(14,141,'[HOLD] Keep voltage-rated wire on plate leads and away from input wiring.')


def block(s,index,x,y):
    a='C8' if index==130 else 'C'+str(index)
    b='C'+str(index+1)
    r=['R'+str(index+i) for i in range(5)]
    start,mid=[s.parts[a]['pins'][str(i)] for i in (1,2)]
    end=s.parts[b]['pins']['2']
    s.part(a,x+25,y,horizontal=True)
    s.part(b,x+71,y,horizontal=True)
    s.net(start,(x,y),a+'.1')
    s.node(start,x,y,'L')
    s.net(mid,a+'.2',b+'.1')
    s.net(end,b+'.2',(x+93,y))
    s.node(end,x+93,y)
    for i in range(2):s.part(r[i],x+13+24*i,y-17,horizontal=True)
    s.net(start,(x+3,y),(x+3,y-17),r[0]+'.1')
    s.net(s.parts[r[0]]['pins']['2'],r[0]+'.2',r[1]+'.1')
    s.rail(s.parts[r[0]]['pins']['2'],(x+19,y-17),False,6)
    s.net(mid,r[1]+'.2',(x+45,y-17),(x+45,y))
    s.rail(mid,(x+31,y),False,5)
    for i in range(2):s.part(r[i+2],x+53,y+10+16*i)
    s.net(mid,(x+53,y),r[2]+'.1')
    n=s.parts[r[2]]['pins']['2']
    s.net(n,r[2]+'.2',r[3]+'.1')
    s.end(n,(x+53,y+18),'L',7)
    s.rail('GND',r[3]+'.2',length=7)
    if index!=130:
        s.part(r[4],x+84,y+18)
        s.net(end,(x+84,y),r[4]+'.1')
        s.rail('GND',r[4]+'.2',length=15)
    return end


def tones(s,clean):
    heading(s,14,25,'Input    /    Split DC block and two independent resistor legs')
    feed=block(s,120 if clean else 140,35,54)
    ref='R5' if clean else 'R23'
    prefix='CL_' if clean else 'DR_'
    tone=prefix+'TONE'
    s.part(ref,154,72)
    s.rail(feed,ref+'.1',True,13,True)
    for i,p in enumerate([13,6,5] if clean else [30,17,16]):
        name='C'+str((2 if clean else 15)+i)
        y=56+25*i
        s.part(name,175,y,horizontal=True)
        n=s.parts[name]['pins']['2']
        s.net(n,name+'.2',pad(s,p,210,y))
        s.rail(n,(182,y),True,6)
        if i==0:s.net(feed,(154,y),name+'.1')
        else:s.net(tone,(154,y),name+'.1')
    s.net(tone,ref+'.2',(154,106))
    s.end(tone,(154,91),'L',4)
    if clean:
        s.part('R6',187,116)
        s.net('CL_BASS_BOTTOM',(187,106),'R6.1')
        s.rail('GND','R6.2',length=5)
    else:s.end('DIRTY_OUT',pad(s,15,119,116), 'L',12)
    s.text(14,106,'[TARGET] Limit track voltage after one capacitor shorts.',1.45,True)
    s.text(14,115,'Take both tone branches from the second capacitor.')
    s.text(14,123,'Check the plate side and each pot wire separately.' if clean else 'Check the follower, each pot wire and RV8 output.')
    s.text(14,131,'[HOLD] Rate either series part for the full voltage.')
    s.text(14,139,'Verify leakage and stray capacitance with the harness.')


def gain(s):
    heading(s,14,25,'V2    /    First stage and RV4 gain')
    gate(s,10,23,43,43)
    cathode(s,11,7,24,43,92)
    plate(s,12,27,77,67)
    block(s,130,111,56)
    s.end('DR_GAIN_TOP',pad(s,21,196,89),'L',7)
    s.part('C9',130,100,horizontal=True)
    s.part('R13',130,116,horizontal=True)
    s.net('DR_GAIN_W',pad(s,22,86,116,True),'R13.1')
    s.net('DR_GAIN_W',(111,116),(111,100),'C9.1')
    s.rail('DR_GAIN_W',(97,116),False,6)
    s.net('DR_G2','C9.2',(149,100),(149,116),'R13.2')
    s.part('R14',160,123)
    s.net('DR_G2',(149,116),pad(s,19,196,116))
    s.net('DR_G2',(160,116),'R14.1')
    s.end('DR_G2',(149,105),length=6)
    s.rail('GND','R14.2',length=3)
    s.text(14,139,'[SPEC] C8 and C131 are the two gain blocks. Return RV4 to GND.')
    s.text(14,146,'[TBD-MEASURE] Check the voltage pulse at each end and at the wiper.')


def drive(s):
    heading(s,14,26,'V2    /    Second stage')
    heading(s,110,26,'V3    /    Third stage and cathode follower')
    plate(s,15,28,50,54)
    s.part('C11',85,73,horizontal=True)
    s.net('DR_P2',(50,54),(50,73),'C11.1')
    s.part('R18',124,73,horizontal=True)
    s.net('DR_C3','C11.2','R18.1')
    s.rail('DR_C3',(95,73),True,7)
    s.part('R19',148,84)
    s.net('DR_G3','R18.2',pad(s,20,193,73))
    s.net('DR_G3',(148,73),'R19.1')
    s.rail('DR_G3',(157,73),False,6)
    s.rail('GND','R19.2',length=7)
    plate(s,21,29,149,55)
    cathode(s,16,10,25,50,98)
    cathode(s,20,14,26,116,98)
    s.part('R22',187,111)
    s.net('DR_CF',pad(s,18,163,100,True),(187,100),'R22.1')
    s.end('DR_CF',(187,100),length=8)
    s.rail('GND','R22.2',length=8)
    s.text(14,138,'[SPEC] DR_P3 joins the V3 gain plate to the follower grid at the socket.')
    s.text(14,145,'[HOLD] Verify the follower heater reference and startup stress.')
