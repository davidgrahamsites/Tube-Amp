"""Build logical harness rows and check actual study pins. Do not edit CAD."""
from pathlib import Path
from itertools import combinations
from collections import Counter
import csv
from hashlib import sha256
import json
from lands import lands
from pot_ends import ends as pot_ends
from contacts import PORTS,TRIAL,GROUPS
from families import FAMILIES

HERE=Path(__file__).resolve().parent
R=HERE.parent
E=R/'evidence'
H=R.parent/'harness-integration'
M=R.parents[1]/'component-selection'/'current-build'
S=R.parent/'simulation'
ORIG=M/'three-board-purchase-position-counts.json'
POTS=H/'results/pot-connectors.csv'
FILES=[HERE/f for f in ['contacts.py','families.py','pot_ends.py','lands.py','pinlist.py']]+[POTS,ORIG,H/'connector-contract.json',
    H/'wire-candidates.json',S/'speaker-selector-candidate.json',S/'mains-selector-part.json',
    M/'aux-bank-connector-parts.json']+[E/(x+'-packages.json') for x in ('main','power','reverb')]+[E/'positions.json']


def read(p):
    return json.loads(p.read_text())


def check(actual,expected,ref):
    want={str(i):('' if node=='-' else node) for i,node in enumerate(expected.split(),1)}
    if actual!=want:raise ValueError((ref,actual,want))


def inputs():
    p={}
    for board in ('main','power','reverb'):
        data=read(E/(board+'-packages.json'))
        for a in data['parts']:
            ref=a['ref']
            if ref.startswith(('JM','JR','JP','JC')) or ref in ('J3','J4'):
                assert ref not in p
                p[ref]=a['pins']
    return p


def match(p):
    legacy=lands()
    old={x['ref'] for x in read(E/'positions.json')['positions'] if x['old_state']=='wire_land'}
    assert len(old)==62 and set(legacy)==old
    assert set(p)==old|set(PORTS)|{'J3','J4'},set(p)^(old|set(PORTS)|{'J3','J4'})
    for ref,(code,net,to) in legacy.items():
        check(p[ref],net,ref)
    for ref,(names,kind,ends) in PORTS.items():
        check(p[ref],names,ref)
        assert len(p[ref])==len(ends.split('|'))
    assert p['J3']=={'S':'GND','T':'PEDAL_SEND'}
    assert p['J4']=={'S':'GND','T':'PEDAL_RETURN','TN':'PEDAL_NORMAL','SN':''}
    assert {k for k,v in legacy.items() if v[0]=='internal'}=={'JM031','JM044'}
    for here,there in (('JM036','JR5'),('JM901','JR1'),('JM901','JM907')):
        assert p[here]==p[there]
    rv={a['ref']:a['pins'] for a in read(E/'reverb-packages.json')['parts']}
    check(rv['NT630'],'DRIVE_REF GND PICKUP_REF','NT630')
    assert p['JR2']['2']==rv['NT630']['1'] and p['JR3']['2']==rv['NT630']['3']
    return legacy


def knobs():
    rows={}
    with POTS.open(encoding='utf-8-sig') as f:
        for x in csv.DictReader(f):
            key=x['pot']
            if key=='RV602':continue
            k=x['terminal']
            assert k==x['cavity'] and x['reserved_cavity4']=='UNASSIGNED'
            assert k not in rows.setdefault(key,{})
            rows[key][k]=x['net']
    assert set(rows)=={f'RV{n}' for n in range(1,10)}
    assert all(set(s)==set('123') for s in rows.values())
    assert rows['RV3']['1']==rows['RV1']['2']=='CL_TREBLE_W'
    assert rows['RV5']['2']==rows['RV8']['1']=='DR_TREBLE_W'
    assert rows['RV9']=={'1':'PRES_TOP','2':'GND','3':'GND'}
    assert rows['RV3']['2']=='CL_G2' and rows['RV4']['1']=='DR_GAIN_TOP'
    return {k:[card[str(i)] for i in (1,2,3)]+['-'] for k,card in rows.items()}


def harness(p):
    legacy=match(p)
    parts={}
    used={}
    def add(tag,family,nodes,ends,explain,refs,existing=False):
        code=FAMILIES[family]
        assert len(nodes)==code[0]==len(ends)==len(refs),(tag,nodes,ends)
        assert tag not in parts
        parts[tag]=dict(type=family,contacts=nodes,far_ends=ends,labels=refs,role=explain,assigned_in_study=existing)
    for tag,(family,places,note) in TRIAL.items():
        nodes=[]
        ends=[]
        labels=[]
        for mark in places.split():
            if mark in legacy:
                group,net,end=legacy[mark]
                assert group==tag and mark not in used
                used[mark]=(tag,len(nodes)+1)
                labels.append(mark+'.1')
            else:
                net=mark
                end={'-':'No terminal','GND':{'C-reset':'SW3 return','M-in':'J1 sleeve and tip break',
                    'M-fb':'Black common sense return'}.get(tag,'Circuit return'),'B_PRE':'V3 pin 6'}[net]
                labels.append('' if mark=='-' else 'Additional branch')
            nodes.append(net)
            ends.append(end)
        add(tag,family,nodes,ends,note,labels)
    for key,nodes in knobs().items():
        labels=[]
        for n,net in enumerate(nodes,1):
            found=[mark for mark,(group,x,_) in legacy.items() if group==key and x==net and mark not in used]
            assert len(found)<=1
            if found:
                used[found[0]]=(key,n)
                labels.append(found[0]+'.1')
            else:labels.append('Additional branch' if net!='-' else '')
        add(key,'MF4',nodes,pot_ends(key,nodes[:3])+['No terminal'],
            'Keep every wiper separate until the specified junction.',labels)
    assert set(used)==set(legacy)-{'JM031','JM044'},set(legacy)-set(used)
    combined={ref for _,_,group,_ in GROUPS for ref in group.split()}
    groups=GROUPS+[(k,v[1],k,'Match by numbered pin.') for k,v in PORTS.items() if k not in combined]
    for key,family,group,note in groups:
        pins=[]
        to=[]
        refs=[]
        for ref in group.split():
            nets,typ,ends=PORTS[ref]
            assert typ==family
            pins+=nets.split()
            to+=ends.split('|')
            refs+=[ref+'.'+str(n) for n in range(1,len(p[ref])+1)]
        existing=key in 'JC021 JC022 JC023 JC024 JC025 JC026 JM901 JM902 JM903 JM036 JR1 JR2 JR3 JR5 JR6 JR7'.split()
        add(key,family,pins,to,note,refs,existing)
    old={ref:dict(net=v[1],destination=v[2],proposed=used.get(ref)) for ref,v in legacy.items()}
    return parts,old

def evaluate():
    p=inputs()
    records,old=harness(p)
    by_size=Counter()
    confusions=[]
    for a,b in combinations(records,2):
        x,y=records[a],records[b]
        if x['type']==y['type']:
            by_size[x['type']]+=1
            confusions.append(dict(first=a,second=b,type=x['type'],different_net_order=x['contacts']!=y['contacts']))
    straight=[{'M-feed','P-feed'},{'JM036','JR5'},{'JM901','JR1'}]
    for row in confusions:
        if row['different_net_order']:code='Different contact order'
        elif {row['first'],row['second']} in straight:code='Opposite ends of one straight cable'
        else:code='Different service or branch'
        row['finding']=code
        row['block']=code!='Opposite ends of one straight cable'
    assert Counter(x['finding'] for x in confusions)=={'Different contact order':141,
        'Opposite ends of one straight cable':3,'Different service or branch':5}
    assert len(set((x['first'],x['second']) for x in confusions))==len(confusions)
    assert all(a['type'] in FAMILIES for a in records.values())
    assert sum(x['assigned_in_study'] for x in records.values())==16
    return dict(hardware_verified=False,assembly_released=False,
        scope='Three board studies only. See panel-ends.json for the separate external reader. Individual labels are electrical nodes. Group and slot proposals are not fitted connectors. Keying must block wrong connections, including partial engagement and identical bodies.',
        evidence={str(f.relative_to(R.parents[1])) if R.parents[1] in f.parents else str(f):sha256(f.read_bytes()).hexdigest() for f in FILES},
        original_labels=old,interfaces=records,
        contact_count=sum(len(v['contacts']) for v in records.values()),
        empty_count=sum(v['contacts'].count('-') for v in records.values()),
        families=FAMILIES,possible_swaps=confusions,swap_count=by_size)


def write():
    d=evaluate()
    print(len(d['original_labels']),len(d['interfaces']),d['contact_count'],d['empty_count'],d['swap_count'],len(d['possible_swaps']))
    (E/'wire-map.json').write_text(json.dumps(d,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
    with (E/'wire-check.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['Study only','Family','Slot','Drawing contact','Net','Far end','Mating view ID','Wire view ID',
                    'Key verified','Wire and insulation','Crimp or torque','Length mm','Measured loop mΩ','Isolation and open tests','Date, instrument and operator','Result'])
        for ref,one in d['interfaces'].items():
            for n,(net,end,label) in enumerate(zip(one['contacts'],one['far_ends'],one['labels'],strict=True),1):
                w.writerow([ref,one['type'],n,label,net,end]+['']*10)
    return d


if __name__=='__main__':write()
