"""Bind the reviewed board identities to a single drawing per physical position."""
import csv, json, re, collections
import chips,packages
from references import HERE,ROOT,OUT,W,sources
PKG=HERE.parent/'packages'
REVIEW=HERE.parent/'review'
ALIAS={'Bourns_3296W_TopAdjust_P2.54':'Potentiometer_Bourns_3296W_Vertical',
       'CP_Radial_D6.3mm_P2.50mm':'Panasonic_EEUFR1H470',
       'CP_Radial_D8.0mm_P3.50mm@EEUFR1H101':'Panasonic_EEUFR1H101',
       'C_Rect_L7.2mm_W7.2mm_P5.00mm':'C_Film_P5_Wide@224CL0045'}
def recipes():
    source=sources()
    items={**chips.profiles(),**packages.profiles()}
    # Q1 uses the manufacturer land pattern. Reuse the body with the local axes turned.
    items['AOS_SOT23_PO00001N']=dict(items['AOS_SOT23'],style='wing90',step='AOS_SOT23_PO00001N.step',
        note='Use the AOS package limits with the maker land pattern. Check pin 1 and the seated height.')
    for row in csv.DictReader((HERE/'recipes.psv').open(),delimiter='|'):
        key=row.pop('package')
        assert key not in items
        for k in ['x','y','z','lead','pitch','stand']:row[k]=float(row[k])
        row['source']=row['source'].split()
        assert set(row['source'])<=set(source),row
        row['step']=re.sub(r'[^a-zA-Z0-9_\-]+','_',key)+'.step'
        items[key]=row
    assert len(items)==len(set(r['step']for r in items.values()))
    return items
def placement_list(boards,shapes):
    chipkeys=chips.binding()
    stockcases=packages.binding()
    info={(r['board'],r['ref']):r['mpn'] for r in csv.DictReader((ROOT/'build-review/evidence/positions.csv').open())}
    prototype=json.loads((W/'return-carrier/revision-k/evidence/identity.json').read_text())['components']
    info.update({('return',k):v['fields'].get('Trial part','') for k,v in prototype.items()})
    for name,data in boards.items():
        for ref,part in data['parts'].items():
            fp=part['fp'].split(':')[-1]
            mpn=info.get((name,ref),'')
            m=[model['file']for model in part['models']if model['available']]
            assert len(m)<=1
            omit=''
            if fp.startswith('MountingHole_'):omit='Mounting hole'
            elif fp.startswith('NetTie-'):omit='Copper bridge'
            elif fp.startswith('TestPoint_'):omit='Test pad'
            elif fp.startswith('SolderWire-'):omit='Carrier wire pads'
            elif (name,ref)==('reverb','R605'):omit='External load'
            key=fp+'@'+mpn
            if key not in shapes and key not in ALIAS:key=fp
            key=chipkeys.get(mpn,ALIAS.get(key,key))
            # Keep custom footprints with their own local axes, pin pitch and lead forms.
            if m:key=stockcases.get(mpn,key)
            if omit:kind='land'
            elif key in shapes:kind='upgrade' if m else 'added'
            else:kind='library'
            if kind=='library':assert m,(name,ref,key)
            yield dict(board=name,ref=ref,mpn=mpn,kind=kind,omit=omit,package=fp,key=key if kind in ('added','upgrade')else '',
                       shift=[2.5,0] if (name,ref)==("reverb","C603") else [0,0],
                       file='' if omit else m[0]if kind=='library'else shapes[key]['step'])
def registry():
    data=json.loads((OUT/'native.json').read_text())['boards']
    specs=recipes()
    places=list(placement_list(data,specs))
    family={}
    for rec in places:
        key=rec['key']
        if not key:continue
        p=data[rec['board']]['parts'][rec['ref']]
        pins=[(j['pin'],j['local'][0]-rec['shift'][0],j['local'][1]-rec['shift'][1]) for j in p['pads'] if j['pin']]
        if key in family:assert sorted(pins)==sorted(family[key]['pins']),(key,pins,family[key])
        else:family[key]={'spec':specs[key],'pins':pins,'example':p}
    assert set(specs)==set(family),set(specs)-set(family)
    c=collections.Counter(r['kind']for r in places)
    assert (sum(c.values()),c['land'],c['added'],c['library']+c['upgrade'])==(740,33,283,424),c
    return data,places,family
if __name__=='__main__':
    b,p,f=registry()
    print(len(f),collections.Counter(r['kind']for r in p))
    print(collections.Counter(r['board']for r in p if r['kind']!='land'))
    print([(r['board'],r['ref']) for r in p if r['key']and f[r['key']]['spec']['fit']=='offset'])
