"""One test-control section, with links to frozen mainland catalog receipts."""
from collections import Counter
from math import ceil
PARTS={
 'driver':'LT3092IST#PBF','buffer':'TLV1814PWR','LDO':'TPS70933DBVR',
 'supervisor':'TPS3808G33DBVR','inv':'SN74HCS14QPWRQ1','or':'SN74HCS32QPWRQ1',
 'and':'SN74HCS08PWR','monitor':'TLV6700DDCR','fet20':'2N7002P,215','fet12':'AO3400A',
 'protect':'BAT54SLT1G','switch':'EVPASKC1A',
 '267':'RT0603BRD07267RL','1k':'RT0603BRD071KL','1k1':'RT0603BRD071K1L',
 '5k1':'PTFR0603B5K10N9','6k8':'PTFR0603B6K80N9','10k':'RT0603BRD0710KL',
 '22k':'RT0603BRD0722KL','33k':'RT0603BRD0733KL','43k2':'PTFR0603B43K2N9',
 '100k':'RT0603BRD07100KL','102k':'RT0603BRD07102KL','1M':'RC0603FR-071ML',
 '2M':'RC0603FR-072ML','10n':'GRM2195C1H103FA01D','100n':'CL21B104KBCNNNC',
 '1u':'GCM31MR71H105KA55L','10u':'GRM32DR71E106KA12L','100u':'EEUFR1H101'}
GROUPS={
 'U10 SET and OUT':{'driver':1,'33k':2,'5k1':1,'1k':1,'267':2,'1k1':8},
 'U7 J2 trip and stored charge':{'monitor':1,'100k':3,'33k':1,'6k8':1,'10k':1,
                         '10n':1,'100n':1,'100u':1,'fet20':2},
 'U11 VP and command levels':{'buffer':1,'100n':3,'2M':1,'1M':2,'100k':4,'10k':3},
 'U11 fault and RUN':{'1M':2,'2M':1,'10k':4,'100k':3,'33k':2,'5k1':2,'fet20':2},
 'U2 pins 1 2 3 12':{'102k':3,'100k':1,'43k2':3,'1k':2,'protect':3},
 'U12 V3':{'LDO':1,'1u':1,'10u':3,'5k1':1,'22k':1,'6k8':1},
 'E M P':{'switch':3,'100n':3,'5k1':3,'100k':3},
 'U13 through U22':{'supervisor':4,'inv':1,'and':4,'or':1,'100n':10,'100k':6,'33k':4},
 'Q6 Q7 Q8 Q11':{'fet12':4,'1M':8,'10n':8,'5k1':4}}

def catalog(offers):
    counts=sum((Counter(x)for x in GROUPS.values()),Counter())
    assert set(counts)==set(PARTS)
    records={}
    for row in offers:records[row['model']]=row
    data=[]
    for key,model in PARTS.items():
        row=records[model]
        x=row['record']
        n=counts[key]
        minimum=x['minBuyNumber']
        ratio=x['theRatio']
        test=ceil(max(minimum,n)/ratio)*ratio
        assert x['productModel']==model and row['total']>=test and row['page'].startswith('https://item.szlcsc.com/')
        data.append(dict(tag=key,model=model,China=x['productCode'],count=n,package=x['encapsulationModel'],
            total=row['total'],min=minimum,ratio=ratio,rounding_trial=test,
            display_CNY=row['display_CNY'],nominal_CNY=round(n*row['display_CNY'],6),
            listing=row['page'],checked=row['checked']))
    return data,dict(lines=len(data),positions=sum(counts.values()),
        display_CNY=round(sum(x['nominal_CNY']for x in data),5),
        rounded_display_CNY=round(sum(x['rounding_trial']*x['display_CNY']for x in data),5),
        groups=GROUPS)
