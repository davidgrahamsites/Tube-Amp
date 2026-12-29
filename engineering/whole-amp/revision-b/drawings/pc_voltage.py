"""Draw the power supply boundaries. Do not infer an installed wire, common plug or rated part."""
from archive import heading,pinout,diode


def port(s,r,x,y,source=False):
    pinout(s,r,x,y,source,(x,y-7,''))
    return r+'.1'


def rectifier(s):
    heading(s,14,27,'High voltage winding    /    Two rectifiers in each leg')
    for j,(tag,y) in enumerate([('A',48),('B',88)]):
        r='JP01'+str(j+1)
        a,b=f'D{3+j*2}',f'D{4+j*2}'
        s.part(a,74,y,flip=True,legend=(74,y-8,''))
        s.part(b,121,y,flip=True,legend=(121,y-8,''))
        s.net('HV_'+tag,port(s,r,25,y,True),a+'.2')
        s.rail('HV_'+tag,(46,y))
        s.net('HV_MID_'+tag,a+'.1',b+'.2')
        s.rail('HV_MID_'+tag,(92,y))
        s.net('B_RECT',b+'.1',(151,y))
    s.net('B_RECT',(151,48),(151,88))
    s.net('B_RECT',(151,68),port(s,'JP006',194,68))
    s.rail('B_RECT',(168,68),False,8)
    heading(s,14,108,'Supply common    /    Keep protective earth separate')
    s.net('GND',port(s,'JP008',26,129,True),(63,129))
    s.node('GND',63,129)
    s.flag('GND',500,49,129)
    s.text(86,111,'[SPEC] JP006 goes to the external precharge network.')
    s.text(86,118,'Bring its output back through JP005. Never bridge the two.')
    s.text(86,125,'[TBD-MEASURE] Confirm the winding center tap and fuses.')


def banks(s):
    heading(s,14,25,'Full rail    /    Keep the two discharge paths separate')
    s.net('B_RAW',port(s,'JP005',24,38,True),(194,38))
    s.node('B_RAW',194,38)
    s.net('GND',(54,108),(130,108))
    s.end('GND',(130,108))
    for r,x,tag,parts in [('C29',54,'A',['R501','R544','R545','R502']),
                          ('C30',106,'B',['R546','R547','R548','R549'])]:
        s.part(r,x,73)
        s.net('B_RAW',(x,38),r+'.1')
        s.net('GND',r+'.2',(x,108))
        branch=x+24
        for j,ref in enumerate(parts):
            y=49+16*j
            s.part(ref,branch,y)
            if j:
                net='BLEED_'+tag+str(j)
                s.net(net,parts[j-1]+'.2',ref+'.1')
                s.end(net,(branch,y-8),length=3)
        s.net('B_RAW',(branch,38),parts[0]+'.1')
        s.net('GND',parts[-1]+'.2',(branch,108))
    for r,x in [('D510',166),('D511',194)]:
        diode(s,r,x,73)
        s.net('B_RAW',(x,38),r+'.1')
        s.net('B_SCREEN',r+'.2',(x,102))
    s.net('B_SCREEN',(166,102),(194,102))
    s.rail('B_SCREEN',(166,102),length=8)
    s.text(14,118,'[SPEC] Return string A directly to C29. Return B to C30. Use local contacts at both ends.')
    s.text(14,125,'Both US1M cathodes face B_RAW. Keep each path across the external choke independent.')
    s.text(14,132,'[HOLD] An open gap can see the full rail. Check both capacitors and restart inhibition.')


def filters(s):
    heading(s,14,25,'Choke output    /    Two separate protection paths')
    s.net('B_SCREEN',port(s,'JP007',25,48,True),port(s,'JP020',184,48))
    s.part('C26',70,60)
    s.net('B_SCREEN',(70,48),'C26.1')
    s.rail('GND','C26.2')
    s.rail('B_SCREEN',(96,48),True,10)
    s.net('B_SCREEN',(133,48),(133,68),port(s,'JP022',184,68))
    heading(s,14,80,'Protected return    /    C13 and C25 in parallel')
    s.part('R17',124,98,horizontal=True)
    s.net('B_PRE',port(s,'JP021',25,98,True),'R17.1')
    s.net('B_EARLY','R17.2',port(s,'JP003',192,98))
    s.net('B_PRE',(98,98),(98,121),port(s,'JP004',48,121,True))
    s.rail('B_PRE',(104,98),True,8)
    s.rail('B_EARLY',(141,98),True,8)
    for r,x,net in [('C13',66,'B_PRE'),('C25',83,'B_PRE'),('C12',161,'B_EARLY')]:
        s.part(r,x,109)
        s.net(net,(x,98),r+'.1')
        s.rail('GND',r+'.2',False,4)
    s.text(14,137,'[SPEC] JP020 and JP021 are the two sides of the cutoff and series regulator.')
    s.text(14,144,'Keep JP022 on the separate screen limiter. Do not link the two outputs.')


def pickup(s):
    heading(s,14,25,'Two independent lanes    /    All six signed readings on each lane')
    for i,x in enumerate((34,132)):
        r='JP02'+str(4+i)
        pinout(s,r,x,56,True,(x,32,''))
        for j in range(6):
            pin=f'{r}.{j+1}'
            xx,y=s.point(pin)
            offset=7+j*4 if j<=2 else 7+(5-j)*4
            net=s.parts[r]['pins'][str(j+1)]
            sel=55+(2.5-j)*8
            s.net(net,pin,(xx+offset,y),(xx+offset,sel),(xx+29,sel))
            s.node(net,xx+29,sel)
    pinout(s,'JP023',34,100,True,(28,91,''))
    s.rail('SCREEN_LIMITED','JP023.1',False,13)
    s.rail('SCREEN_MON','JP023.2',True,12)
    s.text(85,87,'[SPEC] JP023 represents two points on the external screen circuit.',1.41,True)
    s.text(85,95,'JP024 and JP025 identify sensing functions only.')
    s.text(85,102,'Use separate pickups and dividers. Include their reference returns.')
    s.text(85,109,'Do not route raw high voltage to an instrument connector.')
    s.text(14,128,'[TBD-MEASURE] Check missing samples, offset, loading and residual voltage on each lane.')
    s.text(14,135,'A restart indication never proves safe access.')


def bias(s):
    heading(s,14,26,'Negative rectifier    /    Capacitor positive pins to common')
    s.part('R40',52,55,horizontal=True)
    s.net('BIAS_AC',port(s,'JP001',25,55,True),'R40.1')
    s.rail('BIAS_AC',(35,55),True,11)
    s.part('D7',82,55,legend=(82,47,''))
    s.net('BIAS_DIODE_AC','R40.2','D7.1')
    s.rail('BIAS_DIODE_AC',(62,55),False,8)
    s.part('R39',130,55,horizontal=True)
    s.net('BIAS_RAW','D7.2','R39.1')
    s.rail('BIAS_RAW',(100,55),True,12)
    s.part('R38',176,55,horizontal=True)
    s.net('BIAS_FILTER','R39.2','R38.1')
    s.rail('BIAS_FILTER',(142,55),True,12)
    s.net('BIAS_ADJ','R38.2',(194,55))
    s.rail('BIAS_ADJ',(194,55),True,10)
    for r,x,z in [('C28',107,'BIAS_RAW'),('C27',154,'BIAS_FILTER')]:
        s.part(r,x,74,flip=True,legend=(x+4,73,'left'))
        s.net(z,(x,55),r+'.2')
        s.rail('GND',r+'.1',False,8)
    s.part('RV10',194,76,legend=(185,74,'right'))
    s.net('BIAS_ADJ',(194,55),'RV10.1')
    s.net('BIAS_MIN','RV10.2',(202,76),(202,86),(194,86),'RV10.3')
    s.part('R503',194,101)
    s.net('BIAS_MIN',(194,86),'R503.1')
    s.end('BIAS_MIN',(194,91),'L')
    s.rail('GND','R503.2')
    s.text(14,95,'[SPEC] Retain the wiper tie to end 3. Check end stops and open-wiper polarity.')
    s.text(14,103,'BIAS_ADJ is upstream of D440. JP002 takes the protected grid bus.')
    s.text(14,111,'[TBD-MEASURE] Check range and dissipation before exposing the output tubes.')


def reserve(s):
    heading(s,14,25,'Negative sources    /    One active junction in each separate BAV199 package')
    for r,x,y,a,b in [('D440',95,48,'BIAS_OUT','BIAS_ADJ'),('D441',95,82,'BIAS_OUT','BIAS_DUAL'),
                     ('D442',137,82,'BIAS_DUAL','BIAS_START')]:
        s.part(r,x,y,legend=(x,y-8,''))
        s.net(b,r+'.3',(x,y+8),(x+10,y+8),(x+10,y),r+'.2')
    s.end('BIAS_ADJ',(105,48),length=9)
    s.net('BIAS_OUT','D440.1',(59,48),(59,82),'D441.1')
    s.net('BIAS_OUT',port(s,'JP002',24,65,True),(59,65))
    s.node('BIAS_OUT',59,48,'L')
    s.net('BIAS_DUAL',(105,82),'D442.1')
    s.rail('BIAS_DUAL',(109,82),True,11)
    pinout(s,'JP026',183,82,False,(183,74,''))
    s.net('BIAS_START',(147,82),'JP026.1')
    s.rail('BIAS_START',(151,82),True,10)
    s.rail('GND','JP026.2',False,6)
    s.part('R440',42,107)
    s.part('R441',73,96,horizontal=True)
    s.net('BIAS_OUT',(59,82),(59,96),(42,96),'R440.1')
    s.net('BIAS_OUT',(59,96),'R441.1')
    s.rail('GND','R440.2')
    s.part('C440',91,107,flip=True,legend=(95,106,'left'))
    s.net('BIAS_STORE','R441.2',(91,96),'C440.2')
    s.end('BIAS_STORE',(91,96))
    s.rail('GND','C440.1')
    pinout(s,'JP027',185,111,False,(195,107,'left'))
    s.rail('BIAS_ADJ','JP027.1',True,7,True)
    s.end('BIAS_OUT','JP027.2','L',9)
    s.rail('BIAS_STORE','JP027.3',False,7,True)
    s.text(14,130,'[SPEC] Pin 1 is the anode. Tie pin 3 to pin 2 on D440, D441 and D442.')
    s.text(14,137,'[TBD-MEASURE] Prove source transfer and grid bias before enabling high voltage.')


def heater(s):
    heading(s,14,25,'Elevation   /   Six strings of two per arm')
    heading(s,154,25,'12.6 V DC   /   Midpoint')
    for y,rail in [(35,'B_PRE'),(76,'HREF'),(117,'GND')]:
        s.net(rail,(25,y),(196 if rail=='HREF' else (137 if rail=='B_PRE' else 144),y))
        s.node(rail,25,y,'L')
    for i,x0 in enumerate((37,57,77,97,117,137)):
        for j,y in enumerate((35,76)):
            x=x0+7*j
            r1,r2=['R'+str(520+i*4+j*2+k) for k in range(2)]
            s.part(r1,x,y+11)
            s.part(r2,x,y+30)
            a,b,c=[s.parts[r1]['pins']['1'],s.parts[r1]['pins']['2'],s.parts[r2]['pins']['2']]
            s.net(a,(x,y),r1+'.1')
            s.net(b,r1+'.2',r2+'.1')
            s.end(b,(x,y+20),length=3)
            s.net(c,r2+'.2',(x,y+41))
    for n,y,sgn,net in [(9,35,1,'PRE_HEAT_A'),(10,117,-1,'PRE_HEAT_B')]:
        pin='JP0'+str(n).zfill(2)
        xa=165 if n==9 else 173
        s.net(net,(xa,y),port(s,pin,214,y))
        s.node(net,xa,y,'L')
        for j in range(2):
            x=xa+23*j
            p=508+(n-9)+4*j
            top,bottom='R'+str(p),'R'+str(p+2)
            for r,dy in [(top,11),(bottom,30)]:
                yp=y+sgn*dy
                s.part(r,x,yp,flip=sgn<0,legend=(x+4,yp-1,'left'))
            s.net(net,(x,y),top+'.1')
            mid=s.parts[top]['pins']['2']
            s.net(mid,top+'.2',bottom+'.1')
            s.end(mid,(x,y+sgn*20),length=3)
            s.net('HREF',bottom+'.2',(x,76))
    s.text(14,130,'[SPEC] Keep C505, R506 and R507 out. Use the separate 6.3 V winding for the EL34 pair.')
    s.text(14,137,'[TBD-MEASURE] Check heater insulation and the full span during startup, running and shutdown.')
