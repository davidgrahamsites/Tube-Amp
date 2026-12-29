"""Replay the routed assembly under a two-way split of every cubic span."""
import json,sys
from surfaces import E
from routes import load,read,HERE
from sources import digest
from audit import equipment,compare
from band_check import verify
from fanout import external
from rejected import check


def replay():
    cfg,p,t,rows=load()
    bands=read(E/'bands.json')
    for item in (E/'routes.json',HERE/'controls.json'):
        assert bands['design'][item.name]==digest(item)
    base=read(E/'routes.json')
    n=sum(len(r['c'])for r in rows)
    assert n==base['spans']
    dense,extra,limits=verify(cfg,p,t,rows,bands)
    coarse,nearby=compare(rows,extra)
    assert coarse['near']==len(nearby)==len(bands['under5'])
    assert all(x['first']==y['first'] and x['second']==y['second'] and
               abs(x['lower_mm']-y['lower_mm'])<1e-8 for x,y in zip(nearby,bands['under5']))
    bodies,items=equipment(p,dense,cfg,t)
    assert len(bodies)==len(limits)==144
    assert items==base['cylinders_and_boxes']
    fine,alerts=compare(dense,extra.repeat(2))
    assert fine['near']<=coarse['near']
    first={(v['first'],v['second']) for v in nearby}
    assert all((v['first'],v['second'])in first for v in alerts)
    neighbors,errors=external(p,dense,extra.repeat(2))
    before,bad=external(p,rows,extra)
    assert not errors and not bad
    assert min(v[0]for v in neighbors+before)>0
    worst,wire,obstacle=min((v['space_mm'][0],k,v['space_mm'][1])
        for k,v in limits.items()if v['space_mm'])
    used=sum(v['count']>0 for v in limits.values())
    count=sum(v['count']for v in limits.values())
    guard=check(rows,bands)
    return dict(sources={f.name:digest(f)for f in
          (E/'socket-sectors.json',E/'bands.json',E/'landings.json',E/'routes.json')},
        original=n,dense=2*n,number=len(rows),bodies=items,protected=fine['mains']+fine['audio'],
        fine_pairs=fine,critical_pairs=coarse['near'],under_5_in_both=len(alerts),
        dense_min_mm=min(v['min_mm']for v in bodies.values()),
        dense_bend_ratio=min(v['bend_mm']/v['need_mm']for v in bodies.values()),
        wraps=count,paths_with_wraps=used,empty_spans=len(limits)-used,
        worst_wrap=dict(clearance_mm=worst,path=wire,body=obstacle),
        max_span_with_error_mm=max(v['span_bound_mm']for v in limits.values()),
        wrap_limits=limits,terminal_comparisons=14*(len(rows)-1),
        terminal_near=before,terminal_min_fine=neighbors[0],
        rejected=guard,installed=False,release=False)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    d=replay()
    dest=E/'verification.json'
    s=json.dumps(d,indent=1,sort_keys=True,allow_nan=False)+'\n'
    if sys.argv[1:]==['--save']:dest.write_text(s)
    assert dest.read_text()==s
    print(d['dense'],d['critical_pairs'],d['under_5_in_both'],d['worst_wrap'],
          d['dense_min_mm'],d['max_span_with_error_mm'],d['terminal_min_fine'])
