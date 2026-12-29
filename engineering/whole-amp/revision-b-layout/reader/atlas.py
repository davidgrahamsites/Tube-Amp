"""Make a local reader asset from the saved board geometry and China order review."""
from pathlib import Path
import sys
import json
import csv
import re

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'current'))
from adapter import actual,E,sha,read,pcb,version
from tie import strip
from paths import NAMES
from solved_routes import selected


def natural(name):
    return [int(k) if k.isdigit() else k for k in re.split(r'(\d+)',name)]


def polygon(g):
    def ring(r):return [[round(x,4),round(y,4)] for x,y in r.coords]
    if g.is_empty:return []
    if g.geom_type=='Polygon':return [ring(g.exterior),*map(ring,g.interiors)]
    assert g.geom_type in ('MultiPolygon','GeometryCollection')
    return [p for child in g.geoms for p in polygon(child)]


def table(name,key):
    with (E/(name+'.csv')).open(encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    if not key:return rows
    data={v[key]:v for v in rows}
    assert len(rows)==len(data)
    return data


def export(folder=E):
    revision=version()
    plugs=read(E/'b1-plugs.json')
    harness={p['ref']:p for p in plugs['plugs']}
    china=table('b1-china','mpn')
    positions=table('b1-positions',None)
    indices={}
    paths={}
    for tag,name in NAMES.items():
        base=selected(tag,paths)
        geo,plan,audit,native,branches=(read(E/(tag+'-'+k+'.json')) for k in
            ('geometry','routing','audit','native','branches'))
        assert geo['pcb_hash']==audit['pcb_hash']==native['pcb_hash']==branches['pcb_hash']==base['pcb_hash']==sha(pcb(tag))
        assert geo['audit_hash']==sha(E/(tag+'-audit.json'))
        assert not audit['erc'] and not plan['missed']
        assert not any(audit['drc'][k] for k in ('violations','unconnected_items','schematic_parity'))
        assert len(plan['tracks'])==audit['tracks'] and len(plan['vias'])==audit['vias']
        assert base['revision']==revision
        b=actual(tag)
        assert not b.arcs
        layers=geo['layers']
        zones=[]
        for k in audit['planes']:
            i=layers.index(k['layer'])
            shapes=[g for z in b.zones for layer,g in z.fills.items() if layer==k['layer']]
            assert abs(sum(a.area for a in shapes)-k['filled_mm2'])<max(1.,k['filled_mm2']*.001)
            zones.append([k['name'],i,[p for g in shapes for p in polygon(g)],k['filled_mm2']])
        if tag=='reverb':zones.append(['NT630',0,polygon(strip(b).geom),0.])
        nets={}
        for key,q in base['groups'].items():
            n=q['net']
            group=nets.setdefault(n,dict(probes=[],assigned=q['allocated']))
            group['probes'].append(dict(tag=key,start=q['source'],end=q['sink'],r=q['mohm'],
                amp=q['calculation_A'],W=q['watts'],wall_W=q['hole_W'],step=q['grid_mm']))
            if n in branches['groups']:
                test=branches['groups'][n]
                group.update(budget=test['budget_mohm'],paths=len(test['paths']))
        parts={}
        board={v['ref']:v for v in positions if v['board']==tag}
        assert len(board)==audit['parts']
        for ref in sorted(geo['parts'],key=natural):
            v=geo['parts'][ref]
            row=board[ref]
            data=china.get(row['mpn'],{})
            k=parts[ref]=dict(v,value=row['value'],part=row['mpn'],code=data.get('code'),
                domestic=data.get('mainland'),search=data.get('search'),
                package=row['package'],category=row['kind'],review=row['review'])
            k['sheet']=' '.join(v['sheet'].split())
            if ref in harness:k['plug']=harness[ref]
            for num,n,x,y,*_ in v['pads']:
                if not n:continue
                nodes=nets[n].setdefault('pins',[])
                key=ref+'.'+num
                if key not in nodes:nodes.append(key)
        assert len(nets)==audit['nets'] and all(n.get('pins') for n in nets.values())
        for n in nets.values():
            n['pins'].sort(key=natural)
        lengths=audit['track_mm']
        indices[tag]=dict(name=name,outline=geo['outline'],layers=layers,tracks=plan['tracks'],vias=plan['vias'],
            zones=zones,nets=nets,parts=parts,source=audit['pcb_hash'],run=audit['connections'],
            span=[max(p[i] for p in geo['outline']) for i in range(2)],
            pages=audit['source_pages'],track_mm=[lengths.get(q,0.) for q in layers],
            region_count=len(set(r['sheet'] for r in parts.values())))
        print('atlas.py',tag,len(nets),len(parts),len(zones),sum(len(v[2]) for v in zones),flush=True)
    assert sum(len(v['parts']) for v in indices.values())==444
    data=dict(boards=indices,revision=revision,hardware_verified=False,release=False,
        origin_hash=sha(Path(__file__)),probe_files=paths,inputs={k:sha(E/k) for k in ('b1-positions.csv','b1-china.csv','b1-plugs.json')})
    out=folder/'atlas.js'
    out.write_text('window.B1_ATLAS='+json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))+';\n')
    print(out.name,out.stat().st_size,flush=True)


if __name__=='__main__':export()
