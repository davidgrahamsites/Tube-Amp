"""Check solid translations after the independent covers, restraints and wiring are off."""
from geometry import grow, offset, bounding, rear_sweep, gap, closest, wall
from assembly import apart
import speaker


def steps(plan, cfg, key):
    shapes=plan['pieces'][key]
    if key=='Power':
        shapes=shapes+plan['pieces']['fins']
    low=bounding(shapes)
    # The opening is the corridor between the two rear cleats, with both covers off.
    left=cfg['rails'][0][3]+6
    right=cfg['rails'][1][0]-6
    x=max(0,left-low[0])-max(0,low[3]-right)
    final=[x,170,0]
    if key=='kt2':
        # Lower KCH1 past FX after K1 and the expression board are out.
        yield [[0,0,-46],[0,170,-46]]
    if not x:
        yield [final]
        return
    yield [[x,0,0],final]
    depth=cfg['rails'][0][1]-6-low[4]
    if depth>0:
        yield [[0,depth,0],[x,depth,0],final]
    for z in [-65,-71,-90,65,-142,142]:
        if low[2]+z<6 or low[5]+z>377:
            continue
        yield [[0,0,z],[x,0,z],[x,170,z]]
        if depth>0:
            yield [[0,depth,0],[0,depth,z],[x,depth,z],[x,170,z]]


def translated(shapes, positions):
    trace=[]
    current=shapes
    for end in positions:
        nxt=[offset(b,*end) for b in shapes]
        for v,w in zip(current,nxt):
            assert sum(abs(a-b)>1e-6 for a,b in zip(v[:3],w[:3]))==1
            trace.append(bounding([v,w]))
        current=nxt
    return trace


def check_static(path, plan, cfg, terminal):
    from math import sin,radians
    spec=cfg['speaker']
    travel=2*spec['bolt_radius']*sin(radians(spec['angular_error_deg']/2))
    fixed=speaker.evaluate({str(i):v for i,v in enumerate(path)},spec,clock_motion=travel)
    fixed['speaker lead']=min(gap(grow(b),terminal) for b in path)
    fixed['side trim']=min(gap(grow(b),box)for box in cfg['rails']for b in path)
    fixed['left and right']=min(min(t[0]-1,466-t[3])for t in path)
    fixed['floor']=min(t[2]-1 for t in path)
    # The complete panel translates on its own flange, just below the top.
    if not any(t[5]==383 for t in path):
        fixed['top']=min(382-t[5] for t in path)
    return closest(fixed)


def routes(plan,cfg,term):
    q={k:b for k,b in plan['pieces'].items() if k!='fins'}
    q['Power']=q['Power']+plan['pieces']['fins']
    options={}
    for key,shapes in q.items():
        rows=[]
        for pts in steps(plan,cfg,key):
            trail=translated(shapes,pts)
            static=check_static(trail,plan,cfg,term)
            if static[1]<5-1e-6:
                continue
            # For each path identify every component which would intercept it.
            gaps={k:apart(trail,v)for k,v in q.items() if k!=key}
            deps=sorted(k for k,v in gaps.items() if v<5-1e-6)
            rows.append(dict(path=pts,remove_first=deps,fixed=static,gaps=gaps))
            if not deps:
                break
        options[key]=rows
    return options


def order(plan,cfg,term):
    opts=routes(plan,cfg,term)
    priority=['controls']+cfg['panel_parts']+['Main','PE','selector','Power','T05','reverb','fu1','fu2']
    done={}
    for _ in range(len(opts)):
        ready=[k for k,v in opts.items() if k not in done and any(set(row['remove_first'])<=set(done)for row in v)]
        if not ready:
            break
        key=min(ready,key=lambda k:(priority.index(k) if k in priority else len(priority),k))
        can=[v for v in opts[key] if set(v['remove_first'])<=set(done)]
        chosen=min(can,key=lambda v:(len(v['path']),sum(abs(c) for pt in v['path'] for c in pt)))
        gaps={k:v for k,v in chosen['gaps'].items() if k not in done}
        fixed=chosen['fixed']
        if gaps:
            fixed=min((closest(gaps),fixed),key=lambda p:p[1])
        done[key]=dict(key=key,path=chosen['path'],first=chosen['remove_first'],min_gap=fixed,checked=len(gaps))
    failed={k:[sorted(set(r['remove_first'])-set(done)) for r in v]for k,v in opts.items()if k not in done}
    return dict(sequence=list(done.values()),blocked=failed,paths=len(opts),
                cross_checks=sum(o['checked']for o in done.values()),travel=170,
                includes_wiring=False,release=False)
