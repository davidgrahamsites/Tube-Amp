"""Two-timer logical pin lists. Pins start at one. T05-F entries belong to the proposed copy."""
from collections import Counter
from interlock import INV,OR,AND
import fault_hold as hold

class List:
    def __init__(self):self.entries={}
    def add(self,ref,tag,nets,outputs='',inputs='',scope='Control',note=''):
        assert ref not in self.entries,ref
        v=nets.split()if isinstance(nets,str)else nets
        pins={str(i):x for i,x in enumerate(v,1)}if isinstance(v,(list,tuple))else v
        self.entries[ref]=dict(tag=tag,pins=pins,outputs=outputs.split(),inputs=inputs.split(),scope=scope,note=note)
    def series(self,ref,tags,start,end,scope='Control'):
        tags=tags.split()
        nets=[start]+[ref+'_'+str(i)for i in range(1,len(tags))]+[end]
        for i,t in enumerate(tags):
            self.add(ref+(chr(65+i)if len(tags)>1 else ''),t,nets[i:i+2],scope=scope)
    def cap(self,ref,tag,node):
        self.add(ref,tag,[node,'GND'])
    def chip(self,ref,tag,pins,outputs,inputs,supply='V3',note=''):
        self.add(ref,tag,pins,outputs,inputs,note=note)
        self.cap('CX'+ref[1:],'100n',supply)

def gates(m):
    spec=[(17,'inv',INV),(18,'or',OR),(26,'inv',hold.INV),(27,'or',hold.OR),(28,'and',hold.AND)]
    spec += [(19+i,'and',AND[4*i:4*i+4])for i in range(4)]
    for n,tag,groups in spec:
        pins=['']*14
        pins[6]='GND';pins[13]='V3'
        positions=((1,2),(3,4),(5,6),(9,8),(11,10),(13,12))if tag=='inv'else ((1,2,3),(4,5,6),(9,10,8),(12,13,11))
        for group,pair in zip(groups,positions,strict=True):
            for word,pin in zip(group,pair,strict=True):
                if n==18 and word=='OFF':word='START'
                pins[pin-1]={'NC':'NC26','BIND':'GND'}.get(word,word)
        y=' '.join(str(row[-1])for row in positions)
        x=' '.join(str(k)for row in positions for k in row[:-1])
        m.chip('U'+str(n),tag,pins,y,x+' 7 14')
    for n,out,mr in ((13,'R0','MR0'),(14,'R1','MR1'),(15,'R2','MR2'),(16,'R3','MR3'),
                       (23,'S','MR_S'),(24,'T1','MR_T1'),(25,'DONE','T1')):
        k=str(n)
        ct=('NC' if n in (15,16,23)else 'CT')+k
        m.chip('U'+k,'supervisor',[out,'GND',mr,ct,'V3','V3'],'1','2 3 4 5 6')
        m.series('RP'+k,'100k','V3',out)
        if n<15:m.series('RT'+k,'100k 33k 33k','V3',ct)
        if n>=24:m.cap('CT'+k,'1u',ct)
    m.series('RF23','100k','EN','EN_F')
    m.cap('CF23','10n','EN_F')
    for name,wire in (('E','E'),('M','Mwire'),('P','Pwire')):
        path=name+'_SEND'
        m.series('RF'+name,'5k1','V3',path)
        m.add('SW'+name,'switch',{'A':path,'B':wire},note='Normally open. Mechanical pad numbers unresolved.')
        m.series('RD'+name,'100k',wire,'GND')
        m.cap('CF'+name,'100n',wire)

def driver(m):
    m.add('U10','driver',{'1':'ISET','2':'IOUT','3':'VP','TAB':'IOUT'},'1 2 TAB','3')
    m.series('RS10','33k 33k 5k1 1k','ISET','IREF')
    for k in ('A','B'):m.series('RO10'+k,'267','IOUT','IREF')
    for k in range(1,5):m.series('RL'+str(k),'1k1 1k1','IREF','LED1')
    m.chip('U7','monitor','RUN GND RAW_S GND VA NC7','1','2 3 4 5','VA')
    m.series('RH7','100k 100k 100k 33k 6k8','RAW','RAW_S')
    m.series('RB7','10k','RAW_S','GND')
    m.cap('CRUN','10n','RUN')
    m.cap('CX27B','100u','VP')
    m.add('Q1','fet20','RUN SINK_D LED_RETURN','2 3','1')
    m.add('Q3','fet20','RUN CLAMP_D SHUNT_GATE','2 3','1')
    for n,command,drain in ((6,'SINK','SINK_D'),(7,'G7','G4'),(8,'G8','G5'),(11,'DISCHARGE_RELEASE','CLAMP_D')):
        k=str(n)
        gate='DRIVE'+k
        m.add('Q'+k,'fet12',[gate,'GND',drain],'3','1 2')
        m.series('RG'+k,'5k1',command,gate)
        for suffix in ('A','B'):
            m.series('RG'+k+suffix,'1M',gate,'GND')
            m.cap('CG'+k+suffix,'10n',gate)

def analog(m):
    m.add('U12','LDO','IN3 GND NC12E NC12X V3','5','1 2 3 4',note='EN floats. Keep pin 4 open.')
    m.series('RF12','5k1','VP','IN3')
    m.cap('CI12','1u','IN3')
    for k in 'ABC':m.cap('CO12'+k,'10u','V3')
    m.series('RB12','22k 6k8','V3','GND')
    m.chip('U11','buffer','MUTE_DRV SD_DRV VP REF SD_S PLAY_S REF REF F_S REF_RUN RUN_S GND GOOD_RUN GOOD_F',
           '1 2 13 14','3 4 5 6 7 8 9 10 11 12','VP')
    m.series('RV11','2M','VP','REF_A')
    for k in 'AB':m.series('RV11'+k,'1M','REF_A','REF')
    m.series('RZ11','10k','REF','GND')
    for k,src,end in (('S','SDCMD','SD_S'),('P','PLAY','PLAY_S'),('F','FAULTZ','F_S'),('T','V3','REF_RUN')):
        top={'F':'1M','T':'100k 100k 100k 10k'}.get(k,'100k 100k')
        m.series('RH11'+k,top,src,end)
        m.series('RZ11'+k,'10k',end,'GND')
    for k in 'AB':m.cap('CS11'+k,'100n','SD_S')
    m.series('RH11X','1M','RUN','RUN_S')
    m.series('RH11Y','2M','RUN','RUN_S')
    m.series('RZ11X','10k','RUN_S','GND')
    for k,x,y in (('9','GOOD_F','FAULT_BAD'),('10','GOOD_RUN','RUN_BAD')):
        m.add('Q'+k,'fet20',['GATE'+k,'GND',y],'3','1 2')
        m.series('RQ'+k,'5k1',x,'GATE'+k)
        m.series('RPQ'+k,'33k 33k','V3',y)
    m.series('R9','100k','VP','FAULTZ')
    for pin,source,net,r,z in (('1','VP','MODE_BD','8','16'),('2','SD_DRV','SDZ','11','12'),('12','MUTE_DRV','MUTE','14','15')):
        m.series('R'+r,'102k',source,net)
        m.series('R'+z,'43k2',net,'GND'if pin=='1'else 'LOW'+z)
        if pin!='1':m.series('R'+z+'X','1k','LOW'+z,'GND')
        m.add('DCL'+pin,'protect',['GND','VP',net])

def controls():
    m=List()
    gates(m);analog(m);driver(m)
    return m
