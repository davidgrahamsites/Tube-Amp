"""Proposed interface to the archived F carrier. No drawing changes or power permissions."""
import json
from records import W
F=W/'return-carrier/revision-f/evidence/intent.json'
CHANGES={'J2.1':'RAW','J4.1':'E_SEND','J4.2':'E','J5.1':'Pwire','J5.2':'P_SEND',
    'R1.1':'BIAS_ON','R3.1':'AC_ON','R18.2':'PRE_LINP','R19.2':'PRE_LINN',
    'U1.8':'VA','C3.1':'VA'}

def attach(m):
    prior=json.loads(F.read_bytes())
    for ref,item in prior.items():
        if ref in m.entries or ref in ('R10','R13') or ref.startswith('H'):continue
        pins={p:CHANGES.get(ref+'.'+p,('VP'if value=='BENCH_15V'else value or 'NC_U2'))
            for p,value in item['pins'].items()}
        if not pins:continue
        outputs={'U2':'3 21 23 27 29','U1':'1 7','J2':'1 2','J1':'1','J7':'2'}.get(ref,'')
        inputs={'U2':'1 2 4 5 6 7 8 9 10 11 12 13 14 15 17 18 19 20 22 24 25 26 28 30 31 32 33',
               'U1':'2 3 4 5 6 8','J7':'1'}.get(ref,'')
        m.add(ref,item['value'],pins,outputs,inputs,'F interface')
    m.add('JM','MATCH terminals','M_SEND Mwire',scope='New interface',
          note='Proposed pad order. Connector and harness are open.')
    def old(ref,tag,nets,x='',y='',note=''):
        m.add(ref,tag,nets,x,y,'Retained study',note)
    old('D1','ES3D-13-F',{'A':'RAW','K':'VP'},'K','A')
    old('D2','1N4148W-7-F',{'A':'RAW','K':'CHARGE'},'K','A')
    for k in 'ABC':m.series('RA'+k,'499 499','CHARGE','VA','Retained study')
    for k in 'ABCDE':old('CA'+k,'100u','VA GND',note='Positive lead at VA.')
    for k,node,divider in (('3','VP','100k 100k 100k 33k'),('4','VA','100k 100k 24k9 24k9')):
        old('U'+k,'TLV6700DDCR','RUN GND DET'+k+' GND VA NC'+k,'1','2 3 4 5')
        m.series('RUA'+k,divider,node,'DET'+k,'Retained study')
        old('RUB'+k,'10k',['DET'+k,'GND'])
        old('CU'+k,'100n','VA GND')
    old('RRUN','100k','VA RUN')
    old('RSH','33k','VA SHUNT_GATE')
    old('Q2','2N7002K-7','SHUNT_GATE GND DISCHARGE','3','1 2')
    old('RSHD','499','MID_RAW DISCHARGE',note='0.25 W trial.')
    for k in '45':
        old('Q'+k,'2N7002K-7',['G'+k,'LED_RETURN','LED3'],'3 2','1')
        old('RPU'+k,'100k',['VA','G'+k])
    for k,first,second,src,dst in [('1','LED1','LED2','R1_TOP','BIAS_ON'),
        ('2','LED2','LED3','ACIN','AC_ON'),('3','LED3','LED4','PRE_LINP','LINP'),
        ('4','LED4','LED_RETURN','PRE_LINN','LINN')]:
        old('K'+k,'AQY212GS'if int(k)<3 else'AQY221N2SX',[first,second,src,dst],'4','1 2 3',
            'Provisional LED 1 to 2. Bidirectional contact 3 to 4. Check manufacturer drawing.')
        old('RK'+k,'100k',[first,second])
    old('RAC','4M7','ACIN GND')
    old('REQO','22k','EQ_OUT GND')
    old('REQM','22k','EQMID GND')
    m.series('RPARK','43k2 43k2','VP','PARK','Retained study')
    for k in 'AB':old('RPK'+k,'43k2','PARK GND')
    for net in ('AC_P','AC_N','LINP','LINN'):
        old('RB_'+net,'4M7',[net,'PARK'])
        if net.startswith('LIN'):old('CP_'+net,'470p',[net,'GND'])
    return prior

def differences(m,prior):
    rows=[]
    for ref,part in prior.items():
        if ref.startswith('H'):continue
        after=m.entries.get(ref,{})
        for pad,old in part['pins'].items():
            new=after.get('pins',{}).get(pad,'REMOVED')
            changed=old!=new or (after.get('scope')=='Control'and part['value']!=after['tag'])
            if changed:rows.append(dict(pin=ref+'.'+pad,prior=old or 'NC',proposed=new,
                          prior_value=part['value'],proposed_value=after.get('tag','REMOVED')))
    return rows
