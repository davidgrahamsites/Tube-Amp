"""Verify each named net and every physical position after KiCad re-import."""
from pathlib import Path
from collections import defaultdict
import os
import sys
import json
from sources import REV, execute, export, read_xml, sha

HUM=Path(os.environ.get('REN_HUM',Path.home()/'.codex/skills/circuit-design-skill-ladder/references/schematic-humanizer'))
COMPARE=HUM/'scripts/compare_connectivity.py'


def normalized(parts):
    nets=defaultdict(list)
    components=[]
    for r,v in sorted(parts.items()):
        if r.startswith('#'):continue
        components.append(dict(ref=r,value=v['value'],footprint=v.get('footprint',''),device=v['device']))
        for pin,net in sorted(v['pins'].items()):
            if not net:
                net=f'NO_CONNECT_{r}_{pin}'
            nets[net].append(dict(ref=r,pin=pin))
    entries=[dict(name=k,pins=values) for k,values in sorted(nets.items())]
    return dict(schema='schematic-connectivity-v1',components=components,nets=entries)


def exported(xml):
    parts,nets=read_xml(xml)
    empty=[]
    for r,p in parts.items():
        p['device']=p.pop('symbol')
        for n,k in p['pins'].items():
            if k.startswith('unconnected-'):
                assert nets[k]==[[r,n]]
                p['pins'][n]=''
                empty.append([r,n])
    return parts,sorted(empty)


def compare(parts,folder,tag):
    after,empty=exported(folder/(tag+'.xml'))
    a=normalized(parts)
    b=normalized(after)
    paths=[folder/(tag+'-'+x+'.json') for x in ['request','observed']]
    for path,d in zip(paths,(a,b),strict=True):
        path.write_text(json.dumps(d,indent=1,ensure_ascii=False)+'\n')
    assert COMPARE.exists()
    kind=execute([sys.executable,'-B',COMPARE,*paths])
    assert a==b and sha(paths[0])==sha(paths[1])
    return dict(method='schematic-connectivity-v1',tool_sha256=sha(COMPARE),
                before=sha(paths[0]),after=sha(paths[1]),unconnected=empty,report=kind)
