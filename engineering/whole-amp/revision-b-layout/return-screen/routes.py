"""Remove a change of reference without adding ground holes. Use disposable board copies."""
import sys,re,tempfile,json
from pathlib import Path
from math import pi,dist
from shapely import Point,union_all,LineString
from sheet import L,E,read,load_board,planes,digest
from stitch import jobs,refill,paths,uniform,areas
from project_tracks import project
from landmarks import changing,rules
from corridor import find,NETS
sys.path.insert(0,str(L/'power-fit'))
from fit_native import Copper

PAIRS={'main':{'FX_TRIM':'transfer'},'power':{'CH_ALLOW':'In2.Cu','RESET_RAW_N':'In2.Cu'}}


def route(b,net,layer):
    if layer=='transfer':
        assert net=='FX_TRIM'
        from unittest.mock import patch
        k,start,old,end=NETS[net]
        via=(294.,61.5)
        with patch.dict(NETS,{net:(k,start,old,via)}):
            face=find(b,net,'F.Cu')
        with patch.dict(NETS,{net:(k,start,via,end)}):
            deep=find(b,net,'In2.Cu')
        assert face and deep and tuple(face[-1])==tuple(deep[0])==via
        return {'F.Cu':face,'In2.Cu':deep}
    nodes=find(b,net,layer)
    assert nodes
    return {layer:nodes}


def build(s,b,targets):
    c=Copper(s)
    for net,layer in targets.items():
        full=layer in ('F.Cu','transfer')
        nodes=route(b,net,layer)
        assert nodes
        for t in b.tracks:
            if t.net==net and (full or t.layer=='B.Cu'):
                assert t.width==.3
                c.drop(net,t.layer[:-3],t.start+t.end)
        for side,line in nodes.items():c.add(net,side[:-3],.3,*line)
        if layer=='transfer':c.via(net,*nodes['In2.Cu'][0])
        if full:
            match,=[q for q in re.findall(r'\n\t\(via\b.+?\n\t\)',c.board,re.S)if f'(net "{net}")'in q]
            c.board=c.board.replace(match,'',1)
    return c.finish()

def metrics(k,b,tag):
    p=planes(b)
    spans=[r for r in project(b,p)if r['net']==tag]
    vias=[v for v in b.vias if v.net==tag]
    other=[]
    for t in b.tracks:
        if t.net!=tag:continue
        for u in [*b.tracks,*b.vias,*list(b.pads())]:
            if u.net==tag or t.layer not in ([u.layer]if hasattr(u,'layer')else u.layers):continue
            other.append((t.geom.distance(u.geom),u.net))
    return dict(length=sum(v['length']for v in spans),gap=sum(v['missing']for v in spans),
            far=max(v['worst']for v in spans),routes=spans,via_count=len(vias),
            plane_change=sum(row['net']==tag for row in changing(b,p)),
            nearest=min(other))

def run(root,k,targets):
    b,h=read(k)
    f=root/k/(jobs.BOARDS[k]+'.kicad_pcb')
    assert digest(f)==h
    s=build(f.read_text(),b,targets)
    f.write_text(s)
    checked=refill(f)
    assert not checked['counts'] and not checked['ignored']
    after=load_board(f)
    assert not after.warnings
    p,q=uniform(b),uniform(after)
    assert p[0]==q[0]
    for v,w in zip(p[1:],q[1:]):
        assert [x for x in v if x[0]not in targets]==[x for x in w if x[0]not in targets]
    new=areas(after)
    delta={'/'.join(key):v.symmetric_difference(new[key]).area for key,v in areas(b).items()}
    cases={}
    for net,layer in targets.items():
        a,c=metrics(k,b,net),metrics(k,after,net)
        assert a['plane_change']==1 and c['plane_change']==0
        details=dict(before=a,trial=c,via_removed=a['via_count']-c['via_count'],
                     layer=layer,planned=route(b,net,layer))
        cases[net]=details
        print(k,net,'length gap max nearest via',
              [[round(x['length'],4),round(x['gap'],4),round(x['far'],4),x['nearest'],x['via_count']]for x in (a,c)],flush=True)
    assert read(k)[1]==h
    print(k,'changed other fills',delta,flush=True)
    return dict(original=h,results=cases,other_fill_changes_mm2=delta,drc=checked)

def trial():
    jobs.receipt()
    with tempfile.TemporaryDirectory(prefix='fb516-')as d:
        root=paths(Path(d))
        out={k:run(root,k,targets)for k,targets in PAIRS.items()}
    jobs.receipt()
    return dict(boards=out,issued=False,fabrication=False,performance=False)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Keep checks enabled')
    d=trial()
    name=E/'routes.json'
    doc=json.dumps(d,sort_keys=True,indent=1,allow_nan=False)+'\n'
    if sys.argv[1:]==['--save']:name.write_text(doc)
    assert name.read_text()==doc
