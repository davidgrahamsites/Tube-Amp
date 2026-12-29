"""Verify the approved study exports, then read the component lands. Never open a PCB."""
import json
import sys
from pathlib import Path
import re
import sexpdata

HERE = Path(__file__).resolve().parent
REV = HERE.parent
E = REV/'evidence'
BOARDS = REV.parent/'three-board-layout/boards'
sys.path.insert(0,str(REV/'drawings'))
from package_check import location
from sources import sha


def observed(board):
    fp = E/(board+'-packages.json')
    cp = E/(board+'-schematic.json')
    p,q = [json.loads(v.read_text()) for v in (fp,cp)]
    assert p['issue_hash']==sha(cp)
    fs=q['files']
    for name,h in fs.items():
        assert sha(REV/'cad'/board/name)==h,name
    rows = p['parts']
    assert len(rows)==q['observed']['components']
    assert len(set(x['ref'] for x in rows))==len(rows)
    checks = q['checks']
    assert checks['after']==checks['before']
    assert sorted([[r['ref'],k] for r in rows for k,n in r['pins'].items() if not n])==checks['unconnected']
    assert sum(len(r['pins']) for r in rows)==q['observed']['pins']
    assert set(p['packages'])==set(q['packages'])
    packages={}
    for key,h in q['packages'].items():
        file=Path(location(key))
        assert sha(file)==h
        packages[key]=read_pads(file)
    return rows, packages, {fp.name:sha(fp),cp.name:sha(cp)}


def attr(node,want,default=None):
    return next((s[1:] for s in node if isinstance(s,list) and str(s[0])==want),default)


def read_pads(file):
    root=sexpdata.loads(file.read_text())
    rows=[]
    for v in root:
        if not isinstance(v,list) or str(v[0])!='pad' or str(v[2])=='np_thru_hole':
            continue
        layers=[str(x) for x in attr(v,'layers')]
        if not any(t in layers for t in ('*.Cu','F.Cu','B.Cu')):
            assert not v[1],v
            continue
        assert not attr(v,'offset') and not attr(v,'chamfer')
        assert 'B.Cu' not in layers, layers
        x,y,*orient=attr(v,'at')
        angle=orient[0] if orient else 0
        w,h=attr(v,'size')
        assert angle%90==0
        if angle%180:
            w,h=h,w
        kind=str(v[3])
        fraction={'circle':.5,'oval':.5,'rect':0,
                  'roundrect':attr(v,'roundrect_rratio',[None])[0]}[kind]
        assert 0<=fraction<=.5 and (kind!='circle' or w==h)
        assert v[1],(file,v[0:4])
        rows.append((v[1],(x,y,w,h,fraction*min(w,h))))
    return rows


def legacy(board):
    tag=dict(main='Main',power='PowerControl',reverb='Reverb')[board]
    file=BOARDS/f'Renegade_{tag}.kicad_dru'
    data={}
    for row in file.read_text().splitlines():
        if not row.startswith('(rule '):
            continue
        rule=sexpdata.loads(row)
        condition=attr(rule,'condition',[''])[0]
        names=set(re.findall(r"NetName == '([^']+)'",condition))
        if condition:
            assert names and 'only' not in condition
        c=attr(rule,'constraint')
        key=str(c[0])
        value=float(attr(c,'min')[0].removesuffix('mm'))
        for n in names or {'*'}:
            item=data.setdefault(n,{})
            item[key]=max(value,item.get(key,0))
    assert data['*']==dict(clearance=.25,edge_clearance=1,track_width=.30)
    return data,{file.name:sha(file)}
