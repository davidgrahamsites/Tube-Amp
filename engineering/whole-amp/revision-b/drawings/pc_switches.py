"""Two input ladders, latches and the independent gate inhibit."""
from archive import heading,pinout,diode


def buttons(s):
    for j,z in enumerate(['CH','REV']):
        y=50+j*54
        tag='Channel' if not j else 'Reverb'
        heading(s,14,y-24,tag+'    /    Low on closure')
        off=10*j
        a,b,d,e=[f'R{301+off+i}' for i in range(4)]
        dc,df=[f'D{301+off+i}' for i in range(2)]
        cap=f'C{301+off}'
        j1,j2=[f'JC{23+2*j+i:03}' for i in range(2)]
        pinout(s,j1,25,y,True,(25,y-8,''))
        pinout(s,j2,25,y+18,True,(25,y+10,''))
        for ref in (j1,j2):
            q=s.point(ref+'.2')[1]
            s.net('GND',ref+'.2',(37,q))
            s.rail('GND',(37,q),True,8)
        s.part(a,56,y,horizontal=True)
        s.net('PEDAL_'+z,j1+'.1',a+'.1')
        s.rail('PEDAL_'+z,(45,y),True,6)
        s.part(b,86,y-10)
        s.rail('+5V',b+'.1',True,4)
        diode(s,dc,102,y-10)
        diode(s,df,113,y+10)
        s.rail('+5V',dc+'.1',True,4)
        s.rail('GND',df+'.2',False,4)
        s.part(d,125,y,horizontal=True)
        s.net('BTN_'+z,a+'.2',d+'.1')
        s.net('BTN_'+z,j2+'.1',(72,y+18),(72,y))
        s.node('BTN_'+z,72,y+18)
        s.net('BTN_'+z,b+'.2',(86,y))
        s.net('BTN_'+z,dc+'.2',(102,y))
        s.net('BTN_'+z,df+'.1',(113,y))
        s.part(cap,143,y+10)
        s.rail('GND',cap+'.2',False,4)
        s.part(e,162,y,horizontal=True)
        s.net('DB_'+z,d+'.2',e+'.1')
        s.net('DB_'+z,(143,y),cap+'.1')
        s.rail('DB_'+z,(135,y),True,7)
        s.end('DB_'+z+'_INPUT',e+'.2')
        s.text(174,y+12,'To U1 pin '+str(1+2*j))
    s.text(14,134,'[TBD-MEASURE] Keep mute active during connection. A plug short can clock the latch.')
    s.text(14,141,'Require a 100 ms clear interval before arming the external fixture.')


def flips(s):
    for i,tag in enumerate(('CH','REV')):
        y=47+i*53
        heading(s,14,y-20,'Channel selection' if not i else 'Reverb selection')
        s.part('U1',64,y,unit=i+1,legend=(64,y-9,''))
        s.part('U2',122,y,unit=i+1,legend=(129,y-13,'left'))
        src='U1.'+str(1+2*i)
        s.end('DB_'+tag+'_INPUT',src,'L',8)
        d,k,pr,clr,q,qn=['U2.'+str(n) for n in ((2,3,4,1,5,6) if not i else (12,11,10,13,9,8))]
        s.net('CLK_'+tag,'U1.'+str(2+2*i),k)
        s.rail('CLK_'+tag,(84,y),False,7)
        s.rail('+5V',pr,True,10,True)
        s.rail('RESET_N',clr,False,7)
        s.end(tag+'_Q',q,length=26)
        s.net(tag+'_QN',qn,(145,y+2),(145,y+19),(99,y+19),(99,y-2),d)
        s.node(tag+'_QN',145,y+19,'R')
    s.text(14,135,'[SPEC] A rising edge copies the inverted output to the active output.')
    s.text(14,141,'Check RESET_N at both clear inputs. Check the two K1 and K2 contact times separately.')


def reset(s):
    heading(s,14,26,'U3    /    Adjustable supervisor and manual clear')
    pinout(s,'JC011',26,64,True,(26,58,''))
    s.part('R322',60,53)
    s.rail('+5V','R322.1',True,5)
    s.net('MR_N','R322.2',(60,64))
    s.part('U3',103,61,legend=(115,45,'left'))
    s.rail('+5V','U3.4',True,10)
    s.rail('GND','U3.2',False,6)
    s.net('MR_N','JC011.1','U3.3')
    s.rail('MR_N',(44,64),False,6)
    for r,y in [('R323',45),('R324',70)]:s.part(r,74,y)
    s.rail('+5V','R323.1',True,4)
    s.rail('GND','R324.2',False,4)
    s.net('U3_SENSE','R323.2',(74,58),'R324.1')
    s.net('U3_SENSE',(74,58),'U3.1')
    s.node('U3_SENSE',74,58,'L')
    s.part('R321',150,45)
    s.rail('+5V','R321.1',True,5)
    s.net('RESET_RAW_N','U3.6',(150,58),'R321.2')
    s.end('RESET_RAW_N',(150,58),length=9)
    s.part('C321',139,72)
    s.net('RESET_CT','U3.5',(139,64),'C321.1')
    s.end('RESET_CT',(139,64),length=8)
    s.rail('GND','C321.2',False,4)
    s.part('C353',181,45)
    s.rail('+5V','C353.1',True)
    s.rail('GND','C353.2')
    heading(s,14,90,'Schmitt trigger pair    /    Both clear inputs are active low')
    s.part('U1',68,106,unit=3,legend=(68,97,''))
    s.part('U1',128,106,unit=4,legend=(128,97,''))
    s.end('RESET_RAW_N','U1.5','L',10)
    s.net('RESET_INV','U1.6','U1.9')
    s.rail('RESET_INV',(94,106))
    s.end('RESET_N','U1.8',length=16)
    s.text(14,129,'[TBD-MEASURE] Check both thresholds with the actual leakage and probe.')
    s.text(14,136,'Reset alone can be late. Maintain a separate stop path on a falling supply.')


def supplies(s):
    heading(s,14,27,'Filtered +5 V only    /    Return each local bypass to the device')
    for r,u,x,a,b,y,c in [('U1',46,62,14,7,10,'C351'),('U2',127,143,14,7,8,'C352')]:
        s.part(r,u,55,unit=(7 if r=='U1' else 3),legend=(u,36,''))
        s.part(c,x,55)
        for n,m,dx,net in [(a,1,-y,'+5V'),(b,2,y,'GND')]:
            s.net(net,f'{r}.{n}',(x,55+dx),f'{c}.{m}')
            s.end(net,(x,55+dx),length=8)
    heading(s,14,82,'Unused inverters    /    No open inputs')
    for u,x in [(5,53),(6,133)]:
        s.part('U1',x,102,unit=u,legend=(x,93,''))
        s.end('GND','U1.'+str(2*u+1),'L',7)
    s.text(14,125,'[SPEC] Leave pins 10 and 12 open. Check pin 7 and pin 14 on each socket.')
    s.text(14,133,'[TBD-MEASURE] Check the lowest voltage at the farthest load during switching.')


def drivers(s):
    heading(s,14,25,'Interlock input    /    Loss of permission blocks both relay commands')
    pinout(s,'JC031',23,46,True,(20,39,''))
    for pull,x in [('R325',50),('R326',72)]:
        s.part(pull,x,37,flip=True,legend=(x+4,36,'left'))
        s.net('COIL_PERMIT',(x,46),pull+'.1')
        s.rail('GND',pull+'.2',True,5)
    s.net('COIL_PERMIT','JC031.1',(80,46))
    s.node('COIL_PERMIT',80,46)
    s.rail('GND','JC031.2',True,7)
    s.text(108,36,'[SPEC] Ground B on each gate. Y = A AND C.',1.41,True)
    s.text(108,43,'Input C needs active permission. Test either pull-down open.')
    s.text(108,50,'Check both commands during loss of bias, power or mute.')
    for i,x in enumerate([56,148]):
        u=f'U30{i+1}'
        cap=f'C35{i+4}'
        a='CH' if i==0 else 'REV'
        s.part(u,x,88,legend=(x+6,73,'left'))
        s.end(a+'_Q',u+'.3','L',7)
        s.end('COIL_PERMIT',u+'.6','L',7)
        s.end('GND',u+'.1','L',7)
        s.end(a+'_ALLOW',u+'.4',length=6)
        s.rail('+5V',u+'.5',True,10)
        s.rail('GND',u+'.2')
        s.part(cap,x+34,86)
        s.rail('+5V',cap+'.1',True)
        s.rail('GND',cap+'.2')
    s.text(14,119,'[TBD-MEASURE] Test both outputs under load. A stuck transistor can keep a relay closed.')
    s.text(14,127,'Use the separate wet mute to suppress reverb. Keep both power cutoffs independent.')


def channel(s):
    heading(s,14,27,'K1 and K2    /    Two coils share one command')
    s.part('R331',72,81,horizontal=True)
    s.end('CH_ALLOW','R331.1','L',12)
    s.part('R332',90,95)
    s.part('Q1',110,81,legend=(117,80,'left'))
    s.net('CH_GATE','R331.2','Q1.1')
    s.net('CH_GATE',(90,81),'R332.1')
    s.rail('CH_GATE',(84,81),True,10)
    s.net('GND','R332.2',(90,106),(112,106),'Q1.2')
    s.rail('GND',(112,106))
    diode(s,'D333',112,53)
    s.net('COIL_CH','Q1.3','D333.2')
    s.rail('+12V','D333.1',True,8)
    pinout(s,'JC006',181,64,False,(181,57,''))
    s.net('COIL_CH',(112,64),'JC006.1')
    s.rail('COIL_CH',(149,64),True,7)
    s.text(14,39,'[SPEC] Keep the two local catches on Main B.')
    s.text(14,46,'Trace D331, D332 and D333 in parallel.')
    s.text(14,53,'Do not transfer this circuit to K3.')
    s.text(14,126,'[TBD-MEASURE] Check both K1 and K2 at hot pickup and release.')
    s.text(14,134,'Measure the contact order and the normal path independently.')


def reverb(s):
    heading(s,14,26,'K3 only    /    No plain diode across this coil pair')
    s.part('R341',52,87,horizontal=True)
    s.end('REV_ALLOW','R341.1','L',9)
    s.part('Q2',99,87,legend=(106,85,'left'))
    s.part('R342',76,100)
    s.net('REV_BASE','R341.2','Q2.1')
    s.net('REV_BASE',(76,87),'R342.1')
    s.rail('REV_BASE',(66,87),True,7)
    s.net('GND','R342.2',(76,111),(101,111),'Q2.2')
    s.rail('GND',(101,111))
    diode(s,'D342',101,40)
    s.rail('+12V','D342.1',True,5)
    s.part('R343',101,52)
    s.part('R344',101,65)
    for a,b,z in [('D342.2','R343.1','REV_CATCH_A'),('R343.2','R344.1','REV_CATCH_B')]:
        s.net(z,a,b)
        s.end(z,a,'L',9)
    pinout(s,'JC007',190,75,False,(190,67,''))
    s.net('COIL_REV','Q2.3',(101,75),'R344.2')
    s.net('COIL_REV',(101,75),'JC007.1')
    s.rail('COIL_REV',(162,75),True,8)
    diode(s,'D343',141,93)
    s.net('COIL_REV',(141,75),'D343.1')
    s.rail('GND','D343.2',False,15)
    s.text(14,42,'[SPEC] Fit a second series branch at K3.')
    s.text(14,49,'Check D341, R680 and R681 on Reverb B.')
    s.text(14,56,'Keep the TVS cathode on the collector.')
    s.text(14,128,'[TBD-MEASURE] Check turn-off charge, cable spikes and the 25 ms release target.')
    s.text(14,135,'Record a stuck-on test. Keep wet mute available independently.')
