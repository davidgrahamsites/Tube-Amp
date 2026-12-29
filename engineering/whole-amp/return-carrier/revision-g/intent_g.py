"""T05-G electrical intent. Map two-timer source names and isolate the input changes."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
from copy import deepcopy
import sys,json,re
HERE=Path(__file__).resolve().parent
D=HERE.parent
W=D.parent
F=D/'revision-f'
IR=W/'revision-b-layout/carrier-feed/evidence'
SOURCE=W/'revision-b/return-control/evidence/two-timer.json'
sys.path[:0]=[str(HERE/'packages'),str(D/'design')]
from package_map import package_map
from parts import NAME,LIB,AUDIO,BRIDGE,FILTER
CONTROL='G_Control'
NC={'NC26','NC15','NC16','NC23','NC12E','NC12X','NC7','NC_U2','NC3','NC4'}
EXTERNAL={'SWE':'J4','SWM':'JM','SWP':'J5'}
ACTIVE={'U1':FILTER,'U2':BRIDGE,'U5':'https://www.ti.com/lit/ds/symlink/lm7310.pdf',
        'U10':'https://www.analog.com/media/en/technical-documentation/data-sheets/lt3092.pdf'}
NXK='https://www.samyoung.co.kr/download/new/NXK.pdf'
TYPES={'driver':'LT3092','LDO':'TPS70933','buffer':'TLV1814','inv':'HCS14','and':'HCS08',
       'or':'HCS32','monitor':'TLV6700','supervisor':'TPS3808G33','TLV6700DDCR':'TLV6700'}
def read(p):return json.loads(p.read_bytes())
def digest(p):return sha256(p.read_bytes()).hexdigest()


def names(logic):
    change={'JM':'J6','DCL1':'D3','DCL2':'D4','DCL12':'D5','CX27B':'C27'}
    for prefix in ('R','C'):
        k=100
        for r in sorted(logic):
            if r.startswith(prefix)and not re.fullmatch('[RC][0-9]+',r)and r not in change:
                change[r]=prefix+str(k)
                k+=1
    refs={r:change.get(r,r)for r in logic if r not in EXTERNAL}
    assert all(re.fullmatch('[A-Z]+[0-9]+',r)for r in refs.values())
    assert len(refs)==len(set(refs.values()))==270
    return refs


def device(r,tag):
    if r[0]=='R':return 'Device:R'
    if r[0]=='C':return 'Device:C_Polarized'if tag=='100u'else 'Device:C'
    if r[0]=='K':return LIB+':PhotoMOS'
    if r[0]=='Q':return 'Transistor_FET:2N7002'
    if r[0]=='D':return LIB+':BAT54S'if tag=='protect'else 'Device:D'
    return LIB+':'+TYPES[tag]


def item(val,symbol,pins,fp,mpn,code,note,source):
    return dict(value=val,device=symbol,pins=pins,footprint=fp,pad_only=False,datasheet='',
        fields={'Trial part':mpn,'China code':code,'Carrier note':note,'Source ref':source})


def core():
    book=read(SOURCE)
    assert book['hold']and not book['hardware_verified']
    logic=book['components']
    control=package_map()
    fparts=read(F/'evidence/intent.json')
    refs=names(logic)
    by_ref={}
    for src,jack in EXTERNAL.items():
        assert sorted(logic[src]['pins'].values())==sorted(logic[jack]['pins'].values())
    for src,r in refs.items():
        q=logic[src]
        tag=q['tag']
        pad=control[src]['pad']if src in control else {k:k for k in q['pins']}
        assert set(pad)==set(q['pins'])
        pins={}
        for k,signal in q['pins'].items():
            short=''if signal in NC else signal
            assert pins.setdefault(pad[k],short)==short
        if src in control:
            p=control[src]
            value=p['mpn']if r[0] in 'UDQK'else tag
            by_ref[r]=item(value,device(r,tag),pins,p['footprint'],p['mpn'],p['code'],p['basis'],src)
        else:
            orig=deepcopy(fparts['J4' if src=='JM'else src])
            orig['value']='MATCH' if src=='JM'else tag
            orig['pins']=pins
            orig['fields']['Source ref']=src
            by_ref[r]=orig
    for n in range(1,5):
        r='H'+str(n)
        by_ref[r]=fparts[r]
        by_ref[r]['fields']['Source ref']=r
    for r,q in by_ref.items():
        q['datasheet']=ACTIVE.get(r,'')
        q['footprint']=q['footprint'].replace(CONTROL+':',LIB+':')
    counts=Counter(k for p in by_ref.values()for k in p['pins'].values())
    assert len(counts)==172 and counts['']==10 and min(counts.values())>1
    assert len(by_ref)==274 and by_ref['U10']['pins']=={'1':'ISET','2':'IOUT','3':'VP'}
    return by_ref,refs


def active(rows):
    trial=read(IR/'active-feed.json')
    assert trial['hold']and not trial['release']and trial['steady']['peak_limit']['V3_short_increment_mA']<39
    assert trial['remaining_at_322_uA']>0>trial['remaining_at_500_uA']
    assert rows.pop('D1')['pins']=={'2':'RAW','1':'VP'}
    for r in ('C21','C24','C27','C28'):
        if r=='C28':
            assert r not in rows
            rows[r]=deepcopy(rows['C27'])
            rows[r]['fields']['Source ref']='VP fourth'
        q=rows[r]
        assert q['pins']=={'1':'VP','2':'GND'}and q['footprint'].endswith('D8.0mm_P3.50mm')
        q.update(value='330u',datasheet=NXK)
        q['fields'].update({'Trial part':'NXK 25V330 8*11.5','China code':'C165678',
             'Carrier note':'25 V. Samyoung NXK. Four parts on VP. Verify ripple, hot leakage and step loss.'})
    def clone(r,orig,a,b):
        assert r not in rows
        q=deepcopy(rows[orig])
        q['pins']={'1':a,'2':b}
        q['fields']['Source ref']='G input'
        rows[r]=q
        return q
    rows['U5']=item('LM73100RPWR',LIB+':LM73100',{},LIB+':RPW0010A',
        'LM73100RPWR','C3210761','Input study. PG and DNC stay open. IMON and PGTH disabled.','D1 replacement')
    rows['U5']['datasheet']=ACTIVE['U5']
    rows['U5']['pins']=dict(zip(map(str,range(1,11)),('EN5','OV5','','GND','RAW','VP','RAMP','GND','GND','')))
    chain=['RAW','UV1','UV2','UV3','UV4','EN5','OV5','GND']
    resistors=('R30','R31','R32','R33','R34','R36','R37')
    unit,=set(r for r,q in rows.items()if q['fields']['Source ref']=='RPQ9A')
    for j,r in enumerate(resistors):clone(r,'R9'if j<4 else unit,chain[j],chain[j+1])
    assert rows['R37']['value']=='33k'
    q=clone('R35','R9','RAMP','RAMP_C')
    q['value']='100'
    q['fields'].update({'Trial part':'RC0603FR-07100RL','China code':'C105588','Carrier note':'Series resistor at the slew capacitor.'})
    for r,node in [('C30','RAW'),('C31','VP'),('C32','VP')]:clone(r,'C26',node,'GND')
    clone('C33','C13','RAMP_C','GND')
    clone('C34','C13','RAMP_C','GND')
    for r in ('C30','C31','C32','C33','C34'):
        rows[r]['fields']['Carrier note']='Check the retained value and 50 V grade under bias.'
    assert len(rows)==288 and rows['C33']['value']=='220n'
    return rows


def current_set(rows,refs):
    # Keep the two-timer record intact. Reassign two 0603 positions to the output branch.
    report=read(HERE/'transitions/evidence/summary.json')
    case=report['LED']['proposed']
    assert report['hold']and not report['release']and case['I_pass']and case['hold_pass']
    assert case['Rset_ohm']==38100 and case['Rout_ohm']==66.75 and case['Rlim_ohm']==550
    a,b,c,d=[refs['RS10'+k]for k in 'ABCD']
    base=rows[refs['RO10A']]
    assert [rows[x]['value']for x in (a,b,c,d)]==['33k','33k','5k1','1k']
    assert base['value']=='267'and base['pins']=={'1':'IOUT','2':'IREF'}
    assert base['fields']['China code']=='C861265'
    for r in (b,d):
        assert rows[r]['footprint']==base['footprint']
        tag=rows[r]['fields']['Source ref']
        rows[r]=deepcopy(base)
        rows[r]['fields'].update({'Source ref':tag,'Carrier note':'Reassigned to the four parallel 267 ohm U10 OUT resistors.'})
    rows[c]['pins']={'1':'RS10_1','2':'IREF'}
    for r in (a,c):
        rows[r]['fields']['Carrier note']='Part of the 38.1 kOhm SET string. Check LED current and bypass leakage.'


def target():
    rows,mapping=core()
    active(rows)
    current_set(rows,mapping)
    mapping['D1']='U5'
    n=Counter(z for r in rows.values()for z in r['pins'].values())
    assert n['']==12 and len(n)==178 and min(n.values())>=2
    assert all(p['fields']['Trial part']and p['fields']['China code']for r,p in rows.items()
        if not p['pad_only']and r not in {'C4','C5','C6','C7','C8','C9'})
    assert rows['U2']['pins']['4']==rows['U2']['pins']['5']=='GND'
    assert rows['J6']['pins']=={'1':'M_SEND','2':'Mwire'}
    return rows,mapping


if __name__=='__main__':
    assert __debug__
    data,mapping=target()
    print('intent_g.py',len(data),'positions',sum(len(v['pins'])for v in data.values()),'pin functions')
    print('intent_g.py',Counter(x['device']for x in data.values()))
