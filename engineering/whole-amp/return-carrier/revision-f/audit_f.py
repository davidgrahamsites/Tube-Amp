"""Inspect both complete KiCad exports. Check each new series component before contraction."""
from pathlib import Path
from xml.etree import ElementTree as ET
from copy import deepcopy
import json,sys
import lands_f as design
from lands_f import read,D,PARENT,BREAKS
import audit_e as e
from audit_e import a,protected,net


def endpoints(doc,expected):
    assert len(doc.findall('nets/net'))==35 and len(doc.findall('components/comp'))==65
    assert len(doc.findall('nets/net/node'))==153
    labels=set()
    for key in ('BENCH_15V','R1_TOP','LINP','LINN','AC_P','AC_N','MID_RAW','BIAS5'):
        branch=net(doc,key)
        title='02    Input filter and midpoint' if key in ('R1_TOP','MID_RAW','BIAS5') else '03    Left input and controls'
        assert branch.get('name')==(key if key=='BENCH_15V' else '/'+title+'/'+key)
        refs=[(x.get('ref'),x.get('pin'))for x in branch]
        wanted={(r,p) for r,row in expected.items()for p,n in row['pins'].items()if n==key}
        assert set(refs)==wanted and len(refs)==len(wanted)
        labels.add(key)
    for r in BREAKS:
        part,=[c for c in doc.findall('components/comp')if c.get('ref')==r]
        got=part.find('libsource')
        spec=expected[r]
        assert got.get('lib')+':'+got.get('part')==spec['device']
        for field in ('value','footprint'):assert part.findtext(field)==spec[field]
        for name,value in spec['fields'].items():
            assert (part.findtext(f"fields/field[@name='{name}']")or '')==value
        props={x.get('name')for x in part.findall('property')}
        assert not {'exclude_from_board','dnp'}&props and ('exclude_from_bom'in props)==spec['pad_only']
        assert sorted(x.get('pin')for x in doc.findall(f"nets/net/node[@ref='{r}']"))==['1','2']
    return sorted(labels)


def project(doc,expected):
    endpoints(doc,expected)
    out=deepcopy(doc)
    for r,(part,pin,old,new)in BREAKS.items():
        comps=out.find('components')
        comps.remove(comps.find(f"comp[@ref='{r}']"))
        branch,stub=net(out,old),net(out,new)
        move=stub.find(f"node[@ref='{part}']")
        assert move.get('pin')==pin
        branch.remove(branch.find(f"node[@ref='{r}']"))
        branch.append(move)
        out.find('nets').remove(stub)
    return out


def challenge(doc,expected):
    tests=[]
    for r,(_,_,old,new)in BREAKS.items():
        for mode in ('omit','bypass','reversed','wrong_value','wrong_footprint'):
            bad=deepcopy(doc)
            branch,stub=net(bad,old),net(bad,new)
            first,second=(a.find(f"node[@ref='{r}']") for a in (branch,stub))
            if mode=='omit':stub.remove(second)
            elif mode=='bypass':branch.append(deepcopy(second))
            elif mode=='reversed':
                p=first.get('pin')
                first.set('pin',second.get('pin'))
                second.set('pin',p)
            else:bad.find(f"components/comp[@ref='{r}']/"+mode[6:]).text='0'
            try:endpoints(bad,expected)
            except AssertionError:tests.append(r+'-'+mode)
            else:raise AssertionError((r,mode))
    return tests


def run(home,check):
    assert D.parents[2] not in home.parents and home.name=='carrier-f'
    expected=design.base.native_map(design.target())
    assert expected==read(home/'intent.json')
    prior=read(PARENT/'evidence/intent.json')
    older=read(e.PARENT/'evidence/intent.json')
    assert protected.identities()==read(D/'evidence/protected.json')
    records={}
    for key in ('electrical','.'):
        folder=home/key
        erc=read(folder/'erc.json')
        assert len(erc['sheets'])==5 and all(not x['violations']for x in erc['sheets'])
        doc=ET.parse(folder/'request.xml')
        parent=project(doc,expected)
        root=e.parent_projection(parent,prior)
        assert a.normalized(root,older)==older
        records[key]=a.digest(folder/'request.xml')
    tests=a.challenges(root,older)+e.challenge(parent,prior)+challenge(doc,expected)
    assert len(tests)==29
    files={p.name:a.digest(p)for p in home.glob('*.kicad_sch')}
    assert len(files)==5 and all('(rev "T05-F")'in (home/p).read_text()for p in files)
    report=dict(components=expected,checks=tests,no_connect=['U2.16'],xml_sources=records,symbol_anchors=a.symbols(home),
        schematic_hashes=files,pin_count=153,nets_including_nc=35,revision='T05-F',hardware_verified=False,
        operation_authorized=False,release=False)
    if check:assert read(home/'identity.json')==json.loads(json.dumps(report))
    else:(home/'identity.json').write_text(json.dumps(report,indent=1,ensure_ascii=False)+'\n')
    print('audit_f.py 65 parts, 153 pins, two netlists and 29 challenges.')


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]).resolve(),'--check'in sys.argv)
