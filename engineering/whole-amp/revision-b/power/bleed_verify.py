"""Verify capacitor strings, the physical inspection list and use of the older ideal load."""
from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from bleed_cells import E,ARMS,ORDER,NOM
from bias_identity import LINES

R=E.parent
CAPS=('C29','C30')
PADS='Renegade_Selected:Yageo_FMP200_L9.0_D3.9_P15.24'
REFS={r for group in ARMS for r in group}


def read(name):
    return json.loads((E/(name+'.json')).read_text())


def data(name):
    with (E/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def drawing(parts):
    inner=set()
    contacts={}
    for cap,group,leg in zip(CAPS,ARMS,'AB',strict=True):
        c=parts[cap]
        assert c['value']=='56u 600V' and c['pins']=={'1':'B_RAW','2':'GND'}
        nodes=['B_RAW']+[f'BLEED_{leg}{j}' for j in (1,2,3)]+['GND']
        for ref,p,q in zip(group,nodes[:-1],nodes[1:],strict=True):
            r=parts[ref]
            assert r['value']=='220k' and r['mpn']==ORDER and r['package']==PADS
            assert r['pins']=={'1':p,'2':q}
        for i,node in enumerate(nodes[1:-1]):
            actual={r+'.'+pin for r,v in parts.items() for pin,n in v['pins'].items() if n==node}
            assert actual=={group[i]+'.2',group[i+1]+'.1'}
            inner.add(node)
        contacts[cap+'.1']=group[0]+'.1'
        contacts[cap+'.2']=group[-1]+'.2'
    assert inner=={n for p in parts.values() for n in p['pins'].values() if n.startswith('BLEED_')}
    return contacts


def kit(contacts):
    fit,=[v for v in data('one-parts') if v['mpn']==ORDER]
    assert fit['code']=='C1759543' and fit['fit']=='8' and fit['approved']=='0'
    assert fit['retail_pcs']=='10' and fit['extra']=='2'
    uses=[v for v in data('one-uses') if v['mpn']==ORDER]
    assert {v['ref'] for v in uses}==REFS and len(uses)==8
    assert all(v['owner']=='PowerControl' and v['count']=='1' for v in uses)
    gaps=[v for v in data('package-gaps') if v['board']=='power' and v['ref'] in REFS]
    assert len(gaps)==8 and all(float(v['gap_mm'])==13.44 for v in gaps)
    assert all(float(v['air_mm'])==5.5 and float(v['surface_mm']) in (8,10) for v in gaps)
    assert sum('voltage review' in v['disposition'] for v in gaps)==6
    cards=data('inspection-blank')
    assert contacts=={q['location'].split()[1]:q['reference'].split()[2] for q in cards if q['group']=='Termination'}
    assert REFS<={q['location'].split()[1] for q in cards if q['group']=='Voltage'}
    return dict(lead=fit['code'],quantity=8,pack=10,voltage_checks=len(gaps),approved=0)


def warm(text):
    # Exclude local MID nodes in nested vendor models. Keep only global references.
    seen=[]
    level=0
    for line in text.lower().splitlines():
        words=line.partition(';')[0].strip().split()
        if not words or words[0].startswith('*'):continue
        level+=int(words[0]=='.subckt')-int(words[0]=='.ends')
        assert level>=0
        if not level and (words[0] in ('c29','c30','r501','r502') or re.search(r'\bmid\b',line)):
            seen.append(' '.join(words))
    expected=['c29 b_main 0 56u','c30 b_main 0 56u','r501 b_main mid 220k','r502 mid 0 220k']
    assert not level and sorted(seen)==expected,seen
    return expected


def verify(folder):
    cad=read('power-schematic')
    assert cad['observed']['erc']==0 and cad['observed']['pins']==516
    bank=R/'cad/power/02_bank.kicad_sch'
    assert sha(bank)==cad['files'][bank.name]
    rows=read('power-packages')['parts']
    parts={x['ref']:x for x in rows}
    assert len(parts)==len(rows)==224
    contacts=drawing(parts)
    supply=kit(contacts)
    failures=[]
    for tag,ref,key,val in [('cross tie','R547','1','BLEED_A1'),('extra load','R17','1','BLEED_B2'),
            ('shared terminal','R545','2','GND'),('tap','C29','2','BLEED_MID'),('polarity','C30','1','GND'),
            ('grade','R501','mpn','wrong'),('value','R548','value','22k'),('package','R502','package','')]:
        alt=deepcopy(parts)
        row=alt[ref]
        (row['pins'] if key.isdecimal() else row)[key]=val
        try:drawing(alt)
        except AssertionError:failures.append(tag)
        else:raise ValueError(tag)
    decks={v:folder/f'warm-{v}.cir' for v in LINES}
    examples=[warm(f.read_text()) for f in decks.values()]
    assert len(examples)==7 and all(s==examples[0] for s in examples)
    for part in ('Rleak mid 0 220k','.ic v(mid)=220'):
        try:warm(decks[220].read_text()+'\n'+part)
        except AssertionError:failures.append(part)
        else:raise ValueError('A new midpoint dependency escaped the check.')
    old=2*NOM
    new=1/sum(1/(NOM*len(group)) for group in ARMS)
    assert old==new==440000.
    for tag in ['bleed-cells','bleed-tails','bleed-bound']:
        q=read(tag)
        assert not q['release'] and not q['hardware_verified']
        for name,h in q['hashes'].items():
            assert sha((R/'power' if name.endswith('.py') else E)/name)==h,name
    f=[bank,Path(__file__),R/'drawings/power-pins.txt',*decks.values()]
    f+=[E/(n+'.json') for n in ('power-schematic','power-packages','bleed-cells','bleed-tails','bleed-bound','inspection')]
    f+=[E/(n+'.csv') for n in ('one-parts','one-uses','package-gaps','inspection-blank')]
    return dict(hardware_verified=False,release=False,pcb_authorized=False,contacts=contacts,
         supply=supply,rejected=failures,legacy=examples[0],lines_V=LINES,nominal_ohm=new,
         scope='Equal ideal terminal current at any applied bank voltage. No equivalence for faults, measured temperature, leakage, noise, parasitic capacitance or damaged wiring. Verify physical terminations separately.',
         hashes={p.name:sha(p) for p in f})


if __name__=='__main__':
    report=verify(Path(sys.argv[1]))
    (E/'bleed-verify.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')
    print(report['contacts'],len(report['rejected']),'rejected',report['nominal_ohm'])
