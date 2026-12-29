"""Draft the frozen Reverb circuit by function. Preserve every terminal, name and value."""
from pathlib import Path
import sys
from pin_map import check
from library_links import archive_jr4,attach
from drafting import build
from sources import export


def devices(record):
    mapping={'C':'Device:C','R':'Device:R','U':'Amplifier_Operational:OPA2134','D':'Device:D',
             'K':'Relay:G5V-2','H':'Mechanical:MountingHole'}
    parts={}
    for row in record['members']:
        r=row['ref']
        pins={p['pin']:p['net'] for p in record['pads'] if p['ref']==r}
        if r.startswith('JR'):
            device=f'Connector_Generic:Conn_01x{len(pins):02}'
        elif r=='RV601':
            device='Device:R_Potentiometer'
        elif r in ('D603','D604'):
            device='Device:D_Zener'
        elif r in ('C616','C617'):
            device='Device:C_Polarized'
        else:
            device=mapping[r[0]]
        parts[r]=dict(value=row['value'],footprint=row['footprint'],pins=pins,device=device)
    parts['JR4']['footprint']=archive_jr4(parts['JR4']['footprint'])['qualified']
    return parts


def heading(s,x,y,txt):
    s.text(x,y,txt,1.50,True)


def pinout(s,r,x,y,reverse=False,legend=None):
    return s.part(r,x,y,flip=reverse,legend=legend or (x,y-10,''))


def send(s):
    heading(s,14,25,'Effects return    /    Attenuator, clamps and send level')
    pinout(s,'JR1',20,48,True)
    s.net('GND','JR1.2',(29,46),(29,39))
    s.node('GND',29,39)
    s.part('C601',45,48,horizontal=True)
    s.net('PA_RETURN_TO_MIX','JR1.1','C601.1')
    s.rail('PA_RETURN_TO_MIX',(32,48),length=10)
    s.part('R601',65,48,horizontal=True)
    s.net('IN_AC','C601.2','R601.1')
    s.rail('IN_AC',(55,48),True,8)
    s.part('R602',79,59)
    diode(s,'D601',94,39)
    diode(s,'D602',94,59)
    s.part('U10',118,50,legend=(118,42,''))
    s.net('SEND_IN','R601.2','U10.3')
    s.net('SEND_IN','R602.1',(79,48))
    s.net('SEND_IN','D601.2',(94,48))
    # Offset the lower diode. Keep both tees distinct.
    s.net('SEND_IN','D602.1',(94,53),(92,53),(92,48))
    s.rail('SEND_IN',(104,48),True,9)
    s.rail('+15V','D601.1',True,5)
    s.net('GND','R602.2',(79,68))
    s.label('GND',(79,68))
    s.rail('-15V','D602.2',length=6)
    s.part('C602',145,50,horizontal=True)
    s.net('SEND_BUF','U10.1','C602.1')
    s.net('SEND_BUF','U10.2',(108,52),(108,64),(132,64),(132,50))
    s.end('SEND_BUF',(132,64))
    s.part('RV601',168,53,legend=(172,47,'left'))
    s.net('SEND_TOP','C602.2','RV601.1')
    s.rail('SEND_TOP',(157,50),True,10)
    s.rail('GND','RV601.3',length=8)
    s.end('SEND_W','RV601.2',length=13)
    heading(s,14,80,'Tank driver    /    Closed-loop gain of two')
    s.part('U10',84,98,unit=2,legend=(84,90,''))
    s.pin('SEND_W','U10',5,'L',11)
    s.part('R605',129,98,horizontal=True)
    s.part('C603',155,98,horizontal=True)
    pinout(s,'JR2',186,98)
    s.net('DRIVER','U10.7','R605.1')
    s.rail('DRIVER',(110,98),True,8)
    s.net('DRIVE_CAP','R605.2','C603.1')
    s.rail('DRIVE_CAP',(139,98),True,8)
    s.net('TANK_IN','C603.2','JR2.1')
    s.rail('TANK_IN',(168,98),True,8)
    s.rail(s.parts['JR2']['pins']['2'],'JR2.2',length=10)
    s.part('R604',84,114,horizontal=True,flip=True)
    s.part('R603',50,114,horizontal=True,flip=True)
    s.net('DRIVER','R604.1',(102,114),(102,98))
    s.net('DRV_FB','R603.1','R604.2')
    s.net('DRV_FB','U10.6',(70,100),(70,114))
    s.rail('DRV_FB',(60,114),length=8)
    s.end(s.parts['R603']['pins']['2'],'R603.2','L',8)
    s.text(14,137,'[TARGET] Keep the JR2 current loop separate from the pickup return.')
    s.text(14,143,'[TBD-MEASURE] Check the pan load and driver current before setting RV601.')


def diode(s,ref,x,y,flip=False):
    s.component(ref,s.parts[ref]['device'],x,y,angle=90 if flip else 270,legend=(x+3,y-1,'left'))


def recover(s):
    heading(s,14,25,'Pickup    /    Recovery gain and high-frequency rolloff')
    pinout(s,'JR3',20,43,True)
    s.net(s.parts['JR3']['pins']['2'],'JR3.2',(30,41),(30,34))
    s.node(s.parts['JR3']['pins']['2'],30,34)
    s.part('C604',54,43,horizontal=True)
    s.net('TANK_OUT','JR3.1','C604.1')
    s.rail('TANK_OUT',(40,43),length=8)
    s.part('R606',68,55)
    s.part('U11',104,45,legend=(104,36,''))
    s.net('REC_IN','C604.2','U11.3')
    s.net('REC_IN','R606.1',(68,43))
    s.rail('REC_IN',(82,43),True,8)
    s.rail(s.parts['R606']['pins']['2'],'R606.2')
    s.part('C605',104,60,horizontal=True,flip=True)
    s.part('R608',104,75,horizontal=True,flip=True)
    s.part('R607',58,75,horizontal=True,flip=True)
    s.net('REC_FB','U11.2',(89,47),(89,75))
    s.net('REC_FB','C605.2',(89,60))
    s.net('REC_FB','R607.1',(89,75),'R608.2')
    s.rail('REC_FB',(76,75),True,8)
    s.end(s.parts['R607']['pins']['2'],'R607.2','L')
    s.part('C606',151,45,horizontal=True)
    s.net('REC_OUT','U11.1','C606.1')
    s.net('REC_OUT','R608.1',(121,75),(121,45))
    s.net('REC_OUT','C605.1',(121,60))
    s.rail('REC_OUT',(133,45),True,9)
    if 'R609' not in s.parts:
        s.end('WET_TOP','C606.2',length=20)
        s.text(14,96,'[TARGET] Keep the recovered signal inside the amplifier. Use a separate DC command for wet level.')
        s.text(14,103,'[TBD-MEASURE] Check startup, shorted pickup, open pan and maximum recovery swing.')
        return
    pinout(s,'JR4',192,47)
    s.net('WET_TOP','C606.2','JR4.1')
    s.rail('WET_TOP',(165,45),True,10)
    s.end('WET_W','JR4.2','L',9)
    s.net('GND','JR4.3',(182,49),(182,60))
    s.node('GND',182,60,'L')
    heading(s,14,91,'External wet level    /    Wiper buffer')
    s.part('U11',105,107,unit=2,legend=(105,98,''))
    s.part('R609',75,115)
    s.net('WET_W','U11.5',(75,105),'R609.1')
    s.end('WET_W',(75,105),'L',12)
    s.rail('GND','R609.2')
    s.net('WET_BUF','U11.6',(90,109),(90,123),(127,123),(127,107),'U11.7')
    s.end('WET_BUF',(127,107),length=12)
    s.text(14,139,'Archive only. JR4 carries audio out to the original level control.')
    s.text(14,145,'[TARGET] Replace the long audio loop with local gain control.')


def mix(s):
    heading(s,14,25,'Wet mute    /    Two inverting stages')
    s.part('R610',38,49,horizontal=True)
    s.end('WET_BUF','R610.1','L',6)
    s.part('R611',67,49,horizontal=True)
    s.net('WET_MUTE','R610.2','R611.1')
    s.rail('WET_MUTE',(51,49),length=11)
    for i,(x,group,ref,inn,out) in enumerate([
        (98,'SUM','R613','R611.2','SUM_INV'),(166,'OUT_FB','R615','R614.2','OUT_BUF')]):
        unit=i+1
        s.part('U12',x,47,unit=unit,legend=(x,38,''))
        s.part(ref,x,65,horizontal=True,flip=True)
        s.net(group,inn,f'U12.{2+i*4}')
        s.net(group,ref+'.2',(x-15,65),(x-15,49))
        s.end(group,(x-15,65),'L')
        s.net('GND',f'U12.{3+i*2}',(x-15,45),(x-15,35))
        s.node('GND',x-15,35,'L')
        s.net(out,f'U12.{1+i*6}',(x+16,47),(x+16,65),ref+'.1')
        s.end(out,(x+16,65))
        if i==0:
            s.part('R614',133,49,horizontal=True)
            s.net('SUM_INV',(114,47),(123,47),(123,49),'R614.1')
        else:
            s.end(out,(182,47),length=8)
    heading(s,14,80,'Wet injection   /   AC coupling, clamps and dry bypass')
    s.part('R616',40,101,horizontal=True)
    s.end('OUT_BUF','R616.1','L',7)
    s.part('C607',67,101,horizontal=True)
    s.net('OUT_AC','R616.2','C607.1')
    s.rail('OUT_AC',(51,101),True,9)
    s.part('R617',86,111)
    diode(s,'D603',106,110)
    diode(s,'D604',106,125,True)
    s.part('R618',136,101,horizontal=True)
    s.net('WET_AC','C607.2','R618.1')
    s.net('WET_AC','R617.1',(86,101))
    s.net('WET_AC','D603.1',(106,101))
    s.rail('GND','R617.2')
    s.rail('WET_AC',(92,101),True,9)
    s.net('WET_Z_JOIN','D603.2','D604.2')
    s.end('WET_Z_JOIN',(106,118),length=5)
    s.rail('GND','D604.1')
    pinout(s,'JR5',199,103)
    s.net('MIX_OUT','R618.2','JR5.1')
    s.rail('MIX_OUT',(164,101),True,9)
    s.net('GND','JR5.2',(189,103),(189,115))
    s.node('GND',189,115)
    s.part('R612',158,119,horizontal=True)
    s.end('PA_RETURN_TO_MIX','R612.1','L',7)
    s.net('MIX_OUT','R612.2',(176,119),(176,101))
    s.text(14,145,'[TARGET] Keep the K3 contacts near the wet nodes. Do not mute the dry path at R612.')


def bypass(s):
    heading(s,14,25,'Power entry   /   Check the external source before applying either rail')
    pinout(s,'JR6',20,49,True,legend=(20,37,''))
    # JR6 enters from the left. Break the labels out in pin order.
    for n in range(1,6):
        net=s.parts['JR6']['pins'][str(n)]
        j=3-n
        x=37-abs(j)*4
        y=49+j*6
        s.net(net,f'JR6.{n}',(x,49+2*j),(x,y),(48,y))
        s.label(net,(48,y))
        if n in (1,3):
            s.flag(net,n,43,y)
    s.text(69,33,'[SPEC] U10, U11 and U12 use two supply rails.')
    s.text(69,39,'[TARGET] Pair each local supply feed with its return.')
    s.text(69,45,'[TBD-MEASURE] Check ripple at the IC pins under load.')
    heading(s,14,77,'Local bypass    /    One pair per package')
    for i in range(3):
        x=28+i*44
        c=x+18
        s.part('U'+str(10+i),x+2,106,unit=3,legend=(x+4,105,'left'))
        a='C'+str(610+i*2)
        b='C'+str(611+i*2)
        s.part(a,c,98)
        s.part(b,c,114)
        s.net('+15V',f'U{10+i}.8',(x,90),(c,90),a+'.1')
        s.node('+15V',x,90,'L')
        s.net('-15V',f'U{10+i}.4',(x,122),(c,122),b+'.2')
        s.node('-15V',x,122,'L')
        ret=s.parts[a]['pins']['2']
        s.net(ret,a+'.2',b+'.1')
        s.end(ret,(c,106))
    for n,x in enumerate((164,190)):
        a,b=[['C616','C617'],['R619','R620']][n]
        s.part(a,x,98)
        s.part(b,x,114)
        for net,start,y in [('+15V',a+'.1',90),('-15V',b+'.2',122)]:
            s.net(net,start,(x,y))
            if n:
                s.net(net,(164,y),(x,y))
            else:
                s.node(net,x,y,'L')
        s.net(s.parts[a]['pins']['2'],a+'.2',b+'.1')
    if 'NT630' in s.parts:
        s.end('DRIVE_REF',(164,106))
        s.end('GND',(190,106))
    else:
        s.net('GND',(164,106),(190,106))
        s.rail('GND',(178,106),length=6)
    s.text(14,143,'[TARGET] Check the C616 and C617 polarities at assembly.')


def relay(s):
    heading(s,14,25,'K3   /   Both wet nodes return to common with the coil off')
    s.part('K3',102,60,legend=(123,59,'left'))
    diode(s,'D341',55,49 if 'R680' in s.parts else 60)
    s.net('+12V','D341.1',(55,40),(94,40),'K3.1')
    s.end('+12V',(55,40),'L',9)
    lower='D341.2'
    if 'R680' in s.parts:
        s.part('R680',55,61)
        s.part('R681',55,73)
        for name,top,bot,y in [('CATCH_TOP','D341.2','R680.1',55),('CATCH_MID','R680.2','R681.1',67)]:
            s.net(name,top,bot)
            s.end(name,(55,y),'L',6)
        lower='R681.2'
    s.net('COIL_REV',lower,(55,82),(94,82),'K3.16')
    s.end('COIL_REV',(55,82),'L',9)
    s.net('GND','K3.6',(100,40),(108,40),'K3.11')
    s.end('GND',(108,40),length=9)
    s.net('WET_MUTE','K3.4',(102,89))
    s.end('WET_MUTE',(102,89),length=12)
    s.net('WET_AC','K3.13',(110,80))
    s.end('WET_AC',(110,80),length=10)
    s.text(147,45,'[SPEC] Pins 8 and 9 have no connection.')
    s.text(147,52,'[TARGET] Keep the coil loop local to K3.')
    s.text(147,59,'[TBD-MEASURE] Record both release times.')
    s.text(147,66,'Check D342 at Q2 on PowerControl.' if 'R680' in s.parts else 'Archive only. Check both flyback paths.')
    heading(s,14,104,'Mechanical references    /    No electrical pins')
    for i in range(4):
        s.part('H'+str(i+1),30+48*i,116,legend=(30+48*i,122,''))
    s.text(14,142,'[TBD-MEASURE] Check isolation from the chassis with the fasteners installed.')


def reference(folder,target):
    source=check(folder,'Reverb')
    parts=devices(source)
    name='Reverb_Archive'
    title='Reverb   /   Frozen board reference'
    chapters=[('01_send','Send level and tank driver',send),('02_recover','Pickup and wet level',recover),
              ('03_mix','Wet mute and dry mix',mix),('04_bypass','Power entry and bypass',bypass),
              ('05_relay','Mute relay and mounting',relay)]
    notes=['Read this drawing against the original 55 board positions. It includes the original effects bridge interface.',
           'Keep the four unused terminals open. Compare the B development drawing before making any change.',
           'Archive only. Do not use these sheets for fabrication, service or power checks.']
    details=['JR1 to U10A, RV601 and U10B. Follow the pan drive to JR2.',
             'JR3 to U11A. JR4 feeds the wiper signal to U11B.',
             'Follow both K3 shunt points. Check R612 and JR5.',
             'Identify the three rails on JR6. Trace the bypass returns.',
             'Follow COIL_REV to D341 and K3. Check H1 through H4.']
    path,records=build(target,name,title,parts,chapters,notes,descriptions=details)
    attach(target)
    return path,records


if __name__=='__main__':
    directory=Path(sys.argv[1])
    out=Path(sys.argv[2])
    path,pages=reference(directory,out/'ref')
    export(path,out,path.stem,True)
