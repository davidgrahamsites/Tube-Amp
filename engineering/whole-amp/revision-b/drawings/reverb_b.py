"""Reverb B functional sheets. Reuse only the common wiring functions of the board reference."""
from archive import build,attach,send,recover,mix,bypass,relay,heading
from reverb_contract import circuit


def cell(s):
    heading(s,14,25,'Local wet control    /    Use the first cell and U11B')
    s.part('R630',42,51,horizontal=True)
    s.end('WET_TOP','R630.1','L',7)
    s.part('R632',62,41,flip=True,legend=(65,40,'left'))
    s.part('U630',100,53,unit=3,legend=(100,44,''))
    s.net('OTA_MINUS','R630.2','U630.4')
    s.net('OTA_MINUS','R632.1',(62,51))
    s.rail('GND','R632.2',True,6)
    s.rail('OTA_MINUS',(76,51),True,11)
    s.end('BIAS_D','U630.2','L',8)
    s.part('R631',73,68)
    s.net('OTA_PLUS','U630.3',(73,55),'R631.1')
    s.end('OTA_PLUS',(73,55),'L',6)
    s.rail('GND','R631.2')
    s.net('BIAS_ABC','U630.1',(113,55),(113,67))
    s.node('BIAS_ABC',113,67,'L')
    s.part('U11',156,51,unit=2,legend=(156,43,''))
    s.net('GND','U11.5',(142,49),(142,39))
    s.node('GND',142,39,'L')
    s.net('OTA_IO','U630.5','U11.6')
    s.rail('OTA_IO',(122,53),True,12)
    s.part('R634',143,95,horizontal=True)
    s.part('RV631',167,95,horizontal=True,legend=(167,101,''))
    s.part('C630',154,78,horizontal=True)
    s.net('OTA_IO','R634.1',(131,95),(131,53))
    s.net('OTA_IO','C630.1',(131,78))
    s.net('FEEDBACK_R','R634.2','RV631.1')
    s.rail('FEEDBACK_R',(152,95),length=13,left=True)
    s.net('WET_BUF','U11.7',(187,51),(187,95),'RV631.3')
    s.net('WET_BUF','C630.2',(187,78))
    s.net('WET_BUF','RV631.2',(167,87),(177,87),(177,95))
    s.end('WET_BUF',(187,51),length=8)
    heading(s,14,86,'Offset    /    Adjust with no signal')
    s.part('RV630',35,104,legend=(31,103,'right'))
    s.rail('VREF5','RV630.1',True,7)
    s.rail('GND','RV630.3',length=7)
    s.part('R633',68,104,horizontal=True)
    s.net('OFFSET_W','RV630.2','R633.1')
    s.rail('OFFSET_W',(51,104),length=8)
    s.end('OTA_MINUS','R633.2',length=9)
    s.text(14,126,'[TARGET] Start RV630 at 57% of the 5 V reference. Check the voltage at WET_BUF.')
    s.text(14,136,'[TARGET] Start RV631 at 24.47 kΩ. Check full wet against the loaded reference.')
    s.text(14,143,'[TBD-MEASURE] Check both adjustments again after warmup.')


def pnp(s,r,x,y):
    s.component(r,'Transistor_BJT:MMBT3906',x,y,mirror_x=True,legend=(x+6,y-1,'left'))


def current(s):
    heading(s,14,25,'Matched diode current    /    Check the two transistor temperatures')
    s.part('Q630',48,46,flip=True,legend=(41,45,'right'))
    pnp(s,'Q631',89,46)
    s.net('VREF5','Q630.2',(46,34),(91,34),'Q631.2')
    s.end('VREF5',(46,34),'L',6)
    s.part('R635',46,62)
    s.net('DIODE_PAIR','Q630.3','R635.1')
    s.net('DIODE_PAIR','Q630.1','Q631.1')
    s.net('DIODE_PAIR',(46,54),(63,54),(63,46))
    s.end('DIODE_PAIR',(63,54))
    s.rail('GND','R635.2')
    s.rail('BIAS_D','Q631.3',length=11)
    s.text(124,38,'[TARGET] Match Q630 and Q631 under load.')
    s.text(124,45,'[TBD-MEASURE] Check the diode current at U630 pin 2.')
    s.text(124,52,'[TBD-MEASURE] Check rail loss with VREF5 present and absent.')
    heading(s,14,78,'Gain control current    /    Dry at 5 V')
    s.part('U631',61,104,legend=(71,93,'left'))
    s.end('WET_TARGET','U631.3','L',12)
    s.rail('+15V','U631.7',True,10,left=True)
    s.rail('-15V','U631.4',length=5,left=True)
    s.part('R636',109,104,horizontal=True)
    s.net('BIAS_DRIVE','U631.6','R636.1')
    s.rail('BIAS_DRIVE',(95,104),True,10)
    s.part('C631',67,123,horizontal=True,flip=True)
    s.part('R638',63,137,horizontal=True,flip=True)
    s.net('BIAS_DRIVE','R638.1',(85,137),(85,104))
    s.net('BIAS_DRIVE','C631.1',(85,123))
    s.net('BIAS_E','U631.2',(47,106),(47,137),'R638.2')
    s.net('BIAS_E','C631.2',(47,123))
    s.end('BIAS_E',(47,137),'L')
    pnp(s,'Q632',150,104)
    s.net('BIAS_BASE','R636.2','Q632.1')
    s.rail('BIAS_BASE',(125,104),length=10,left=True)
    s.part('R637',152,86)
    s.net('BIAS_E','R637.2','Q632.2')
    s.end('BIAS_E',(152,95),'L',7)
    s.rail('VREF5','R637.1',True,8)
    s.part('R639',152,119)
    s.net('BIAS_ABC','Q632.3','R639.1')
    s.end('BIAS_ABC',(152,112),length=11)
    s.rail('-15V','R639.2',length=4)
    s.text(14,147,'[SPEC] Leave U631 pins 1, 5 and 8 open.')


def command(s):
    heading(s,14,24,'Controller interface    /    Low selects dry')
    s.part('JR7',22,49,flip=True,legend=(22,37,''))
    for n in range(1,5):
        net=s.parts['JR7']['pins'][str(n)]
        x=38 if n in (2,3) else 31
        y=51-2*(n-1)
        z=57-6*(n-1)
        s.net(net,f'JR7.{n}',(x,y),(x,z),(47,z))
        s.node(net,47,z)
        if n in (1,2):s.flag(net,3+n,42,z)
    for ref,x,net in [('R645',84,'WET_PWM'),('R646',120,'WET_ENABLE')]:
        s.part(ref,x,49)
        s.rail(net,ref+'.1',True,9)
        s.rail('GND',ref+'.2')
    s.text(155,38,'[TARGET] Keep the 31.25 kHz signal')
    s.text(155,43,'away from the spring pickup.')
    s.text(155,51,'[TBD-MEASURE] Check the reference')
    s.text(155,56,'drop between JR7 and JR6.')
    heading(s,14,70,'Command filter    /    Independent return to dry')
    for x,ref,n in [(48,'U632','WET_PWM'),(141,'U633','WET_ENABLE')]:
        s.part(ref,x,102,flip=True,legend=(x,111,''))
        s.rail(n,ref+'.6',True,10,left=True)
    s.net('GND','U632.1',(32,100),(32,92))
    s.node('GND',32,92,'L')
    s.net('VREF5','U632.3',(32,104),(32,113))
    s.node('VREF5',32,113,'L')
    s.part('R647',93,89,horizontal=True)
    s.net('LEVEL_SOURCE','U632.4',(69,102),(69,89),'R647.1')
    s.end('LEVEL_SOURCE',(69,102))
    s.net('LEVEL_SLOW','R647.2',(117,89),(117,100),'U633.1')
    s.rail('LEVEL_SLOW',(105,89),True,7)
    s.part('R648',92,119,horizontal=True)
    s.end('VREF5','R648.1','L',9)
    s.net('LEVEL_FAST','R648.2',(117,119),(117,104),'U633.3')
    s.end('LEVEL_FAST',(117,119))
    s.part('C632',176,114)
    s.net('WET_TARGET','U633.4',(176,102),'C632.1')
    s.end('WET_TARGET',(176,102),length=10)
    s.rail('GND','C632.2')
    s.text(14,136,'[TARGET] Charge C632 through R648 on reset. Wait for 20 valid samples.')
    s.text(14,143,'[TBD-MEASURE] Check the dry voltage, leakage and loss of VREF5.')


def support(s):
    heading(s,14,24,'Unused stages    /    Check the parked cell before release')
    s.part('U630',51,49,unit=1,legend=(51,38,''))
    s.part('R643',31,39,flip=True,legend=(34,38,'left'))
    s.part('R642',31,61)
    for r,pin,y,n in [('R643',13,47,'PARK_M'),('R642',14,51,'PARK_P')]:
        s.net(n,r+'.1',(31,y),f'U630.{pin}')
        s.end(n,(31,y),'L',6)
    s.rail('GND','R643.2',True,5,left=True)
    s.rail('GND','R642.2')
    s.part('R644',66,62)
    s.net('PARK_BIAS','U630.16',(66,51),'R644.1')
    s.end('PARK_BIAS',(66,51))
    s.rail('-15V','R644.2')
    for unit,x,r,net,pi,po in [(4,102,'R640','BUF_LO',7,8),(2,144,'R641','BUF_HI',10,9)]:
        s.part('U630',x,44,unit=unit,legend=(x,35,''))
        s.part(r,x+2,61)
        s.end('GND',f'U630.{pi}','L',6)
        s.net(net,f'U630.{po}',r+'.1')
        s.end(net,(x+2,52))
        s.rail('-15V',r+'.2')
    s.part('NT630',191,46,legend=(191,35,''))
    s.end('DRIVE_REF','NT630.1','L',7)
    s.end('GND','NT630.2',length=5)
    s.rail('PICKUP_REF','NT630.3',length=9,left=True)
    s.text(170,66,'[TARGET] Join returns only here.')
    heading(s,14,80,'Bypass    /    Keep each pair local to its package')
    s.part('U630',28,108,unit=5,legend=(30,107,'left'))
    for a,b,x in [('C633','C634',47),('C635','C636',79)]:
        s.part(a,x,100)
        s.part(b,x,116)
        s.net('GND',a+'.2',b+'.1')
        s.end('GND',(x,108))
        for n,p,y in [('+15V',a+'.1',92),('-15V',b+'.2',124)]:
            s.net(n,p,(x,y))
            if x==47:
                s.net(n,(x,y),(26,y),'U630.'+('11' if y==92 else '6'))
                s.node(n,26,y,'L')
            else:s.node(n,x,y,'L')
    s.text(66,88,'U631',1.35,True)
    for ref,c,x in [('U632','C637',117),('U633','C638',173)]:
        s.part(ref,x,108,unit=2,legend=(x+5,107,'left'))
        s.part(c,x+22,108)
        for n,p,other,y in [('VREF5',5,1,92),('GND',2,2,124)]:
            s.net(n,f'{ref}.{p}',(x,y),(x+22,y),f'{c}.{other}')
            s.label(n,(x,y),'L')
    s.text(14,138,'[TBD-MEASURE] Measure pickup error with the tank driver loaded.')
    s.text(14,145,'[TBD-MEASURE] Check both command lines for coupling into U11A.')


def draw(folder,target):
    c=circuit(folder)
    chapters=[('01_send','Send level and tank driver',send),('02_recover','Spring recovery',recover),
              ('03_cell','Wet level and offset',cell),('04_bias','Wet current control',current),
              ('05_command','Panel and pedal command',command),('06_mix','Wet mute and dry mix',mix),
              ('07_bypass','Power entry and bypass',bypass),('08_relay','Mute relay and mounting',relay),
              ('09_support','Return junction and support',support)]
    notes=['Development only. Check the complete amplifier, connectors and power sequence before selecting parts.',
           'JR7 carries the level command. The original JR4 audio control is retired. Keep K3 independent.',
           'Review the changed parts and package holds in the engineering reader. Leave PCB layout on hold.']
    descriptions=['JR1 to JR2 through U10 and RV601. Check the drive return.',
        'JR3 to the U11A recovery stage. Keep pickup current local.',
        'Adjust the offset with RV630. Set the wet level with RV631.',
        'Follow U631 and Q632 to the U630 bias input.',
        'JR7 and the two selector switches set the dry default.',
        'R616 limits current. R612 keeps the dry signal connected.',
        'JR6 carries the supply rails and the coil conductors.',
        'Check D341 and R680 to R681. Follow D342 at the driver.',
        'Check NT630, the unused stages and the bypass returns.']
    target,pages=build(target,'Reverb_B','Reverb   /   Development',c.parts,chapters,notes,descriptions=descriptions)
    attach(target.parent)
    return target,pages
