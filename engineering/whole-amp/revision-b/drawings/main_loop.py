"""Main low-voltage loop. Draw each attenuator, buffer, signal return and unused pin."""
from archive import pinout,heading
from main_input import pad


def clean_out(s):
    heading(s,14,26,'Clean output    /    Before attenuation')
    s.part('C6',59,53,horizontal=True)
    s.end('CL_P2','C6.1','L',18)
    s.part('R43',87,68)
    s.net('CLEAN_OUT','C6.2',pad(s,31,136,53))
    s.net('CLEAN_OUT',(87,53),'R43.1')
    s.net('CLEAN_OUT',(107,53),(107,82),pad(s,44,136,82))
    s.rail('CLEAN_OUT',(76,53),True,8)
    s.rail('GND','R43.2',length=11)
    s.text(155,47,'[SPEC] Both points are internal.',1.5,True)
    s.text(155,55,'Check C6 before the divider.')
    s.text(155,63,'Leave both wires off the jacks.')
    s.text(155,71,'Use JM902 for the pedal loop.')
    s.text(155,79,'Check for DC if C6 fails short.')
    heading(s,14,99,'Drive output    /    After RV8')
    s.text(14,108,'Follow DIRTY_OUT from JM015 to R913. Check both dividers on the next sheet.')
    s.text(14,116,'Allow for cable capacitance and coupling at the high impedance end.')
    s.text(14,124,'[HOLD] Keep both channel leads away from the bridge, the heater pair and relay current.')


def dividers(s):
    for row in range(2):
        heading(s,14,24+55*row,'Drive    /    U900B to K2' if row else 'Clean    /    U900A to K2')
        y=43+row*55
        r=['R'+str(901+row*12+i) for i in range(7)]+['R952' if row else 'R912']
        prefix='DRT_' if row else 'CLN_'
        tap,ip,buf=[prefix+k for k in ['TAP','IN','BUF']]
        cap='C906' if row else 'C905'
        s.part('U900',143,y+2,unit=1+row,legend=(143,y-6,''))
        for j,x in enumerate((37,60,83)):s.part(r[j],x,y,horizontal=True)
        s.end('DIRTY_OUT' if row else 'CLEAN_OUT',r[0]+'.1','L',7)
        for j in range(2):
            n=prefix+'DIV_N'+str(j+1)
            s.net(n,r[j]+'.2',r[j+1]+'.1')
            s.rail(n,(46+j*23,y),False,7)
        s.part(cap,117,y,horizontal=True)
        s.net(tap,r[2]+'.2',cap+'.1')
        s.rail(tap,(96,y),True,8)
        for j,x in enumerate((91,104)):
            s.part(r[3+j],x,y+11)
            s.net(tap,(x,y),r[3+j]+'.1')
        s.net('GND',r[3]+'.2',(91,y+21),(104,y+21),r[4]+'.2')
        s.end('GND',(104,y+21))
        s.part(r[5],126,y+11)
        s.net(ip,cap+'.2','U900.'+str(5 if row else 3))
        s.net(ip,(126,y),r[5]+'.1')
        s.rail(ip,(129,y),True,8)
        s.rail('GND',r[5]+'.2',length=7)
        s.net(buf,'U900.'+str(6 if row else 2),(135,y+4),(135,y+17),(154,y+17),(154,y+2))
        s.net(buf,'U900.'+str(7 if row else 1),(165,y+2))
        s.rail(buf,(159,y+2),True,11,True)
        for j,z in enumerate((y-5,y+13)):
            s.part(r[6+j],179,z,horizontal=True)
            s.net(buf,(165,y+2),(165,z),r[6+j]+'.1')
            s.end(s.parts[r[6+j]]['pins']['2'],r[6+j]+'.2',length=5)
    s.text(14,133,'[SPEC] Return each buffer output directly to the negative input.')
    s.text(14,141,'Use independent 100 ohm paths to the SEND and RETURN normal contacts.')


def jacks(s):
    heading(s,14,25,'JM902    /    Separate send and normal contacts')
    pinout(s,'JM902',26,68,True)
    s.part('J3',140,45,legend=(140,34,''))
    s.part('J4',140,90,legend=(140,79,''))
    for n in range(1,6):
        net=s.parts['JM902']['pins'][str(n)]
        j=3-n
        x=61-abs(j)*9
        y=68+j*12
        s.net(net,f'JM902.{n}',(x,68+2*j),(x,y),(75,y))
        s.node(net,75,y)
    s.end('GND','J3.S',length=7)
    s.end('PEDAL_SEND','J3.T',length=17)
    s.end('GND','J4.S',length=7)
    s.net('PEDAL_NORMAL','J4.TN',(156,92),(156,108))
    s.end('PEDAL_NORMAL',(156,108),length=5)
    s.part('R100',186,102)
    s.net('PEDAL_RETURN','J4.T',(186,90),'R100.1')
    s.end('PEDAL_RETURN',(186,90),length=5)
    s.rail('GND','R100.2',length=8)
    s.text(14,116,'[SPEC] Pin 2 serves J3. Pin 4 serves J4. Leave J4 sleeve normal open.')
    s.text(14,125,'With J4 empty, the tip touches the tip normal. The return plug opens that contact.')
    s.text(14,134,'[TBD-MEASURE] Check shell isolation, contact order and the break interval.')
    s.text(14,142,'Capture both plug directions into the actual cable load.')


def gain(s):
    heading(s,14,26,'U901    /    Noninverting gain before the filter')
    s.part('U901',114,62,legend=(117,50,''))
    s.part('R908',67,60,horizontal=True)
    s.end('PEDAL_RETURN','R908.1','L',18)
    s.net('FX_IN','R908.2','U901.3')
    s.rail('FX_IN',(88,60),True,8)
    s.rail('+15V','U901.7',True,12,True)
    s.rail('-15V','U901.4',length=9, left=True)
    s.part('R909',70,92,flip=True,legend=(74,91,'left'))
    s.part('RV901',70,111,legend=(76,109,'left'))
    s.part('R910',102,92,horizontal=True)
    s.part('R911',131,92,horizontal=True)
    s.net('FX_FB','U901.2',(90,64),(90,92))
    s.net('FX_FB','R909.2',(70,81),(90,81))
    s.net('FX_FB',(90,92),'R910.1')
    s.rail('FX_FB',(76,81),True,6,True)
    s.net('FX_TAP','R910.2','R911.1')
    s.rail('FX_TAP',(114,92),False,8)
    s.net('FX_LV_GAIN_OUT','U901.6',(161,62))
    s.node('FX_LV_GAIN_OUT',161,62)
    s.net('FX_LV_GAIN_OUT','R911.2',(148,92),(148,62))
    s.net('FX_TRIM','R909.1','RV901.1')
    s.end('FX_TRIM',(70,101),'L',5)
    s.net('GND','RV901.2',(74,111),(74,120),(70,120),'RV901.3')
    s.end('GND',(70,120),'L',6)
    s.text(164,82,'[SPEC] Pins 1, 5 and 8 stay open.')
    s.text(164,91,'Use the 20 dB bridge setting.')
    s.text(164,100,'Start RV901 at 2091 ohms.')
    s.text(164,109,'Check the wiper strap.')
    s.text(14,135,'[HOLD] Set final gain with the winding and the complete mixer load.')
    s.text(14,143,'An open wiper must leave the full track in series with R909.')


def external(s):
    heading(s,14,25,'Fixture connections    /    One filter and one bridge')
    for k,x in enumerate([34,134]):
        r='JM90'+str(6+k)
        pinout(s,r,x,47,True)
        for j in [1,2]:
            net=s.parts[r]['pins'][str(j)]
            y=47 if j==1 else 45
            s.net(net,r+'.'+str(j),(x+15,y),(x+15,y+(6 if j==1 else -6)))
            s.end(net,(x+15,y+(6 if j==1 else -6)),length=7)
    s.text(21,64,'To the filter. Return pin 2 to signal common.')
    s.text(120,64,'From the muted secondary. Verify polarity.')
    heading(s,14,80,'Spring module    /    Dry feed to JR1 and mixed return from JR5')
    for k,x in enumerate([34,134]):
        r='JM036' if k else 'JM901'
        pinout(s,r,x,102,True)
        for j in [1,2]:
            net=s.parts[r]['pins'][str(j)]
            y=102+(2 if k else 0) if j==1 else (102 if k else 100)
            s.net(net,r+'.'+str(j),(x+15,y),(x+15,y+(6 if j==1 else -6)))
            s.end(net,(x+15,y+(6 if j==1 else -6)),length=7)
    s.text(21,121,'JM901 to JR1. Use pins 1 and 2 only.')
    s.text(120,121,'JR5 to JM036. Leave pin 3 open at both ends.')
    s.text(14,135,'[HOLD] Keep both bridge power outputs off signal common.')
    s.text(14,143,'PA_RETURN_TO_MIX names the dry feed only. The PA340 is absent.')


def supply(s):
    heading(s,14,25,'Local supply    /    Check the rail order at both cable ends')
    pinout(s,'JM903',27,48,True)
    for n in range(1,4):
        net=s.parts['JM903']['pins'][str(n)]
        j=2-n
        x=49-abs(j)*8
        y=48+j*10
        s.net(net,f'JM903.{n}',(x,48+2*j),(x,y),(71,y))
        s.node(net,71,y)
        if n!=2:s.flag(net,910+n,60,y)
    s.end('GND',pad(s,32,109,49,True),length=16)
    s.end('B_PRE',pad(s,4,164,49,True),length=16)
    heading(s,14,74,'Bypass    /    One pair for each amplifier')
    s.part('U900',40,101,unit=3,legend=(42,100,'left'))
    for k,x in enumerate([66,127]):
        a='C'+str(901+k*2)
        b='C'+str(902+k*2)
        s.part(a,x,93)
        s.part(b,x,109,flip=True,legend=(x+3,108,'left'))
        s.net('GND',a+'.2',b+'.2')
        s.end('GND',(x,101),length=10)
        for ref,p,name,y in [(a,'8','+15V',84),(b,'4','-15V',118)]:
            s.net(name,ref+'.1',(x,y))
            if k==0:s.net(name,(x,y),(38,y),'U900.'+p)
            s.end(name,(x,y),length=10)
    s.text(156,88,'[SPEC] C901 and C902 serve U900.')
    s.text(156,96,'C903 and C904 serve U901.')
    s.text(156,104,'Check both pins at each socket.')
    s.text(14,136,'[HOLD] Check shared return voltage with the bridge switching and the relays active.')
    s.text(14,144,'Keep GND separate from protective earth up to the approved bond.')
