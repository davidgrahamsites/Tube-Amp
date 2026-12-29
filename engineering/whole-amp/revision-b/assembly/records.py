"""Decode the three development drawings and compare independent pin and wire records."""
from collections import defaultdict
from pathlib import Path
from hashlib import sha256
import csv
import json

E=Path(__file__).resolve().parents[1]/'evidence'
NAMES={'main':'Main','power':'PowerControl','reverb':'Reverb'}
TIE={'NT630.1':'DRIVE_REF','NT630.2':'GND','NT630.3':'PICKUP_REF'}


class Inputs:
    def __init__(self):
        self.hashes={}

    def read(self,name):
        path=E/name
        self.hashes[name]=sha256(path.read_bytes()).hexdigest()
        if name.endswith('.json'):
            return json.loads(path.read_text())
        with path.open(encoding='utf-8-sig',newline='') as f:
            return list(csv.DictReader(f))


def topology(src):
    positions={(r['board'],r['ref']):r for r in src.read('one-positions.csv')}
    assert len(positions)==484
    nets=defaultdict(list)
    pins=defaultdict(list)
    opens=[]
    sites=set()
    for k,name in NAMES.items():
        for part in src.read(k+'-packages.json')['parts']:
            ref=part['ref']
            identity=(name,ref)
            assert identity not in sites
            sites.add(identity)
            pos=positions[identity]
            assert pos['value']==part['value']
            for idx,net in part['pins'].items():
                p=ref+'.'+str(idx)
                pins[p].append((name,net))
                if net:
                    nets[k,net].append(p)
                else:
                    opens.append((name,p))
    assert sites==positions.keys()
    ledger={(row['drawing'],row['net']):row['positions'].split() for row in src.read('conductor-ledger.csv')}
    assert {k:sorted(v) for k,v in nets.items()}=={k:sorted(v) for k,v in ledger.items()}
    assert (sum(map(len,nets.values())),len(nets),len(opens))==(1042,259,32)
    assert all(len(p)==len(set(p))>=2 for p in nets.values())
    for k,v in TIE.items():
        assert pins[k]==[('Reverb',v)]
    return nets,pins,opens,positions


def wires(src,pins):
    rows=src.read('wire-check.csv')
    contacts={(r['Study only'],int(r['Slot'])):r for r in rows}
    assert len(rows)==len(contacts)==180
    expected={(q['end'],i) for q in src.read('one-ends.csv') for i in range(1,1+int(q['slots']))}
    assert expected==contacts.keys()
    official=src.read('wire-map.json')['interfaces']
    expected_map={}
    for name,entry in official.items():
        for n,(net,far,pin) in enumerate(zip(entry['contacts'],entry['far_ends'],entry['labels'],strict=True),1):
            expected_map[name,n]=(entry['type'],net,far,pin)
    assert {k:(v['Family'],v['Net'],v['Far end'],v['Drawing contact']) for k,v in contacts.items()}==expected_map
    for r in rows:
        key=r['Drawing contact']
        n=r['Net']
        assert r['Result']==''
        if key=='Additional branch':
            assert n!='-'
        elif key:
            assert len(pins[key])==1 and (pins[key][0][1] or '-')==n,(key,n,pins[key])
        else:
            assert n=='-' and r['Far end']=='No terminal'
    assert sum(r['Net']=='-' for r in rows)==20
    assert sum(r['Drawing contact']=='Additional branch' for r in rows)==21
    extra=[]
    seen=set()
    for p in src.read('panel-ends.csv'):
        ctrl=p['control']
        s=int(p['slot'])
        assert (ctrl,s) not in seen
        seen.add((ctrl,s))
        if ctrl=='RV602':
            assert p['alpha_lug']==str(s) and p['plug']=='External PH3'
            assert p['current_net']==['CTRL_RETURN','PANEL_WIPER','VREF5'][s-1]
            assert (ctrl,s) not in contacts
            extra.append(p)
            continue
        r=contacts[ctrl,s]
        assert r['Net']==p['current_net']
        assert r['Far end']==f"{ctrl} Alpha lug {p['alpha_lug']} ({p['track']})",r
    assert len(extra)==3 and seen=={(k,s) for k in ['RV'+str(n) for n in range(1,10)]+['RV602'] for s in (1,2,3)}
    return contacts,extra
