"""Specify a two-resistor change. Reject all other differences in H copper or symbols."""
from pathlib import Path
from unittest.mock import patch
import sys
HERE=Path(__file__).resolve().parent
H=HERE.parent/'feedback-layout'
E=HERE/'evidence'
sys.path.insert(0,str(H))
import plan_h as h
from plan_h import read,save,sha,SCH,PRO,PCB,PAGE,BLOCK,VIA,routes
TAG='T05-K'
PARTS={'R219':('10','921420','C861082'),'R220':('267','921603','C861265')}
NETWORK={r:[PARTS[r][0],*q[1:]]if r in PARTS else q for r,q in h.NETWORK.items()}

def parent():
    seal=read(H/'evidence/seal.json')
    assert seal['revision']=='T05-H' and seal['hold'] and not seal['release']
    h.source()
    for group,folder in [('files',H/'board'),('evidence',H/'evidence'),('inputs',H.parent)]:
        for name,digest in seal[group].items():assert sha(folder/name)==digest,name
    return seal

def identity():
    d=read(H/'evidence/identity.json')
    assert d==h.identity()
    d['revision']=TAG
    rows=d['components']
    for ref,(value,page,code) in PARTS.items():
        line=read(E/(page+'.json'))
        item=line['record']
        part='RT0603BRD07'+value+'RL'
        assert (item['productModel'],item['productCode'],item['encapsulationModel'])==(part,code,'0603')
        assert line['page']==f'https://item.szlcsc.com/{page}.html'
        assert line['total']==sum(int(line[k]or 0)for k in ('Jiangsu','Guangdong'))>=20
        assert '±0.1%' in item['productName'] and '100mW' in item['productName']
        row=rows[ref]
        assert row['value']=='499' and row['footprint']==h.RES
        row['value']=value
        row['fields'].update({'Trial part':part,'China code':code})
    assert rows['R17']['value']=='10k' and rows['C148']['value']=='2.2n'
    return d

def shapes(folder):
    with patch.object(h,'identity',return_value=identity()):
        return h.shapes(folder)

def placement(folder,drawings):
    with patch.object(h,'identity',return_value=identity()):
        return h.placement(folder,drawings)

def native_bytes(name):
    data=(H/'board'/name).read_bytes()
    if not (name.endswith('.kicad_sch') or name==PCB):return data
    s=data.decode()
    assert '(rev "T05-H")' in s
    if name==PCB:assert s.count('T05-H')==3
    s=s.replace('T05-H',TAG)
    if name==PAGE or name==PCB:
        book=identity()['components']
        for ref in PARTS:
            start=s.index('(property "Reference" "'+ref+'"')
            stop=s.index('(pad "1"' if name==PCB else '(pin "1"',start)
            region=s[start:stop]
            for key,old in [('Value','499'),('Trial part','RT0603BRD07499RL'),('China code','C861432')]:
                pat=f'(property "{key}" "{old}"'
                assert region.count(pat)==1,(ref,key)
                new=book[ref]['value']if key=='Value'else book[ref]['fields'][key]
                region=region.replace(pat,f'(property "{key}" "{new}"')
            s=s[:start]+region+s[stop:]
    return s.encode()
