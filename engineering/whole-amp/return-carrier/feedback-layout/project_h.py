"""Prepare and compare the isolated twenty-sheet feedback layout in a private working folder."""
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from shutil import copyfile
import re,sys
from plan_h import HERE,G,E,OVERLAY,SOURCE,NAME,PAGE,PCB,SCH,PRO,TAG,BLOCK,NETWORK,read,source,sha,save,identity,packages


def sheet(text):
    # Require the exact exported filter overlay. Fill the three library fields.
    assert '(rev "G trial")'in text
    for ref,item in packages().items():
        start=text.index('(property "Reference" "'+ref+'"')
        stop=text.index('(pin "1"',start)
        sub=text[start:stop]
        key='(property "Footprint" ""'
        assert sub.count(key)==1
        old=sub[sub.index(key):]
        rest=old[len(key):]
        fields={'Footprint':item['footprint'],**item['fields']}
        added=''.join(f'(property "{n}" "{v}"'+rest for n,v in fields.items())
        text=text[:start]+sub.replace(old,added)+text[stop:]
    return text.replace('(rev "G trial")','(rev "T05-H")')


def prepare(work):
    seal=source()
    assert work.name=='carrier-h'and HERE.parents[3] not in work.parents
    parent=G/'board'
    for key in seal['files']:
        if key==PCB:continue
        dest=work/key
        dest.parent.mkdir(parents=True,exist_ok=True)
        if key.endswith('.kicad_sch'):
            raw=sheet((OVERLAY/PAGE).read_text())if key==PAGE else (parent/key).read_text()
            raw=raw.replace('T05-G',TAG).replace('2026-12-26','2026-12-27')
            assert '(rev "T05-H")'in raw and 'T05-G'not in raw
            dest.write_text(raw)
        else:copyfile(parent/key,dest)
    save(work/'identity.json',identity())
    for q in ('pages','plots'):(work/q).mkdir(exist_ok=True)
    print('project_h.py',len(seal['files'])-1,'native inputs and libraries')


def verify(work):
    rep=read(work/'erc.json')
    assert len(rep['sheets'])==20 and not rep['ignored_checks']
    assert set(rep['included_severities'])=={'warning','error','exclusion'}
    assert not any(s['violations']for s in rep['sheets'])
    xml=ET.parse(work/'request.xml')
    refs={item.get('ref'):item for item in xml.findall('components/comp')}
    data=identity()
    assert data==read(work/'identity.json')
    parts=data['components']
    assert len(refs)==291 and set(parts)==set(refs)
    for ref,spec in parts.items():
        row=refs[ref]
        assert all(row.findtext(field)==spec[field]for field in ('value','footprint')),(ref,spec)
        if ref in NETWORK:
            fields={p.get('name'):p.text for p in row.findall('fields/field')}
            assert all(fields[k]==v for k,v in spec['fields'].items())
    pins={}
    names={}
    for net in xml.findall('nets/net'):
        full=net.get('name')
        key=full.split('/')[-1]
        assert key not in names
        names[key]=full
        for node in net.findall('node'):
            p=node.get('ref'),node.get('pin')
            assert p not in pins
            pins[p]='' if full.startswith('unconnected-')else key
    assert pins=={(r,n):v for r,q in parts.items()for n,v in q['pins'].items()}
    count=Counter(pins.values())
    assert count.pop('')==12 and len(pins)==799
    assert len(count)==179 and min(count.values())>=2
    control=read(SOURCE/'identity.json')['components']
    diffs=[[r,n,v,pins[r,n]]for r,q in control.items()for n,v in q['pins'].items()if pins[r,n]!=v]
    assert diffs==[['U1','6','EQMID','FB']]
    keysets={net:sorted(r+'.'+n for (r,n),v in pins.items()if v==net)for net in ('EQMID','FB','COMP')}
    assert keysets['FB']==['R219.2','R220.1','U1.6']
    assert keysets['COMP']==['C148.1','R220.2']
    assert 'U1.7' in keysets['EQMID']and pins['C148','2']=='GND'
    result=dict(**BLOCK,sheets=20,version=rep['kicad_version'],positions=len(refs),
        named_nets=len(count),links=sum(n-1 for n in count.values()),pin_functions=len(pins),
        intentional_open=12,erc=0,ignored_checks=[],old_pin_changes=diffs,nodes=keysets,
        source=sha(OVERLAY/PAGE),board_parent=source()['files'][PCB])
    assert result['links']==608
    return result


if __name__=='__main__':
    assert __debug__
    mode,base=sys.argv[1:3]
    folder=Path(base).resolve()
    if mode=='prepare':prepare(folder)
    elif mode=='read':
        r=verify(folder)
        save(folder/'electrical.json',r,'--check'in sys.argv)
        print('project_h.py',r['positions'],r['links'],r['nodes'])
    else:raise ValueError(mode)
