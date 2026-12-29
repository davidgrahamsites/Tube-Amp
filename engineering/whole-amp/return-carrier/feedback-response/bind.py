"""Bind the simulated circuit to native K. Require exact SPICE text for all 72 cases."""
import argparse
from hashlib import sha256
import json
from matrix import CHOSEN,CORNERS
import fixture as f
from fixture import h,p

K=f.HERE.parent/'revision-k'
SOURCE=K/'evidence'
E=f.HERE/'evidence'
OUT=E/'binding.json'
NAMES=('baseline','search','pairs','low','high','noise','crosscheck')


def copper(path):
    return json.loads(path.read_text().split('=',1)[1].strip().rstrip(';'))


def readback(parts,area):
    seal=h.read(SOURCE/'seal.json')
    assert seal['revision']=='T05-K' and seal['hold'] and not any(seal[k] for k in
        ('operation_authorized','release','hardware_verified','order'))
    for group,folder in [('files',K/'board'),('inputs',K.parent),('evidence',SOURCE)]:
        for name,expected in seal[group].items():
            assert h.digest(folder/name)==expected,name
    pcb=copper(SOURCE/'copper.js')
    old=copper(h.E/'copper.js')
    assert pcb['hash']==seal['files']['T05_Return.kicad_pcb']
    for k in ('tracks','vias','planes','layerNames'):
        assert pcb[k]==old[k]
    assert set(pcb['parts'])==set(old['parts'])
    spec=h.read(SOURCE/'identity.json')['components']
    new={'R219':('10','921420'),'R220':('267','921603')}
    assert set(spec)==set(parts)
    for ref,x in parts.items():
        y=spec[ref]
        a,b=old['parts'][ref],pcb['parts'][ref]
        if ref not in new:
            assert x==y and a==b,ref
            continue
        value,page=new[ref]
        item=h.read(SOURCE/(page+'.json'))['record']
        assert item['encapsulationModel']=='0603' and '±0.1%' in item['productName']
        assert x['value']=='499' and y['value']==value==b['name']
        assert x['pins']==y['pins']==b['pins']
        assert x['footprint']==y['footprint'] and a['pads']==b['pads'] and a['pose']==b['pose']
        assert item['productModel']==b['part']==y['fields']['Trial part']
        assert item['productCode']==b['code']==y['fields']['China code']
    actual=h.area(pcb)
    assert area==actual
    assert spec['R17']['value']=='10k' and spec['C148']['value']=='2.2n'
    return spec,actual,pcb['hash']


def check():
    parts,area,_=h.evidence()
    spec,actual,pcb=readback(parts,area)
    decks=[]
    for label,states in [('low',p.STATES[:4]),('high',p.STATES[4:])]:
        table=h.read(E/(label+'.json'))['rows']
        per_state=[(s,z) for s in states for z in [(1.,1.,1.)]+CORNERS]
        assert len(per_state)==len(table)==36
        for row,(state,scale) in zip(table,per_state):
            assert all(row[k]==v for k,v in p.key(state).items()) and list(scale)==row['scales']
            before=f.deck(parts,area,state,CHOSEN,scale)
            after=h.fixture(spec,actual,state,factors=scale)
            assert before==after
            assert len(after)==len(set(s.split()[0] for s in after))
            decks.append(sha256('\n'.join(after).encode()).hexdigest())
    assert len(set(decks))==72
    files=[SOURCE/'seal.json',SOURCE/'identity.json',SOURCE/'copper.js',K/'board/T05_Return.kicad_pcb',
           f.HERE/'bind.py',SOURCE/'delta.json']
    for name in NAMES:
        path=E/(name+'.json')
        result=h.read(path)
        assert result['hold'] and not result['release'] and not result['hardware_verified']
        for file,expected in result['files'].items():
            assert h.digest(h.g.WHOLE/file)==expected,file
        files.append(path)
    return dict(revision='T05-K',board_sha256=pcb,hold=True,release=False,hardware_verified=False,
                identical_decks=len(decks),deck_sha256=decks,
                files={str(path.relative_to(h.g.WHOLE)):h.digest(path) for path in files})


if __name__=='__main__':
    assert __debug__
    api=argparse.ArgumentParser(description=__doc__)
    group=api.add_mutually_exclusive_group(required=True)
    group.add_argument('--save',action='store_true')
    group.add_argument('--check',action='store_true')
    args=api.parse_args()
    data=check()
    if args.save:
        OUT.write_text(json.dumps(data,indent=2)+'\n')
    else:
        assert h.read(OUT)==data
    print('bind.py T05-K',data['board_sha256'],data['identical_decks'],'identical circuits')

