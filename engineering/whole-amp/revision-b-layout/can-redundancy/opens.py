"""Trace the intact resistor ladders and inject one open in the actual copper at a time."""
from collections import defaultdict,Counter
from shapely import Point,union_all
import itertools

CANS=['C29','C30']
ROWS=[['R501','R544','R545','R502'],['R546','R547','R548','R549']]
INNERS=['BLEED_'+ab+str(k)for ab in 'AB'for k in range(1,4)]
TARGETS=['B_RAW']+INNERS
GND=['C29.2','C30.2','R502.2','R549.2']
BANK=[f'{ref}.{n}'for ref in CANS+sum(ROWS,[])for n in ['1','2']]
assert len(BANK)==20


def trace_id(t):
    a,b=sorted([t.start,t.end])
    return f'{t.net}/{t.layer}/{a}/{b}'


def verify(board):
    components={p.ref:p for p in board.footprints}
    for k,string in enumerate(ROWS):
        expected=['B_RAW']+INNERS[3*k:3*k+3]+['GND']
        for ref,x,y in zip(string,expected,expected[1:]):
            part=components[ref]
            assert part.value=='220k'and {p.number:p.net for p in part.pads}=={'1':x,'2':y}
        cap=components[CANS[k]]
        assert cap.value=='56u 600V'and {p.number:p.net for p in cap.pads if p.number}=={'1':'B_RAW','2':'GND'}
    assert all(len([p for p in board.pads()if p.net==n])==2 for n in INNERS)
    assert not any(z.net in TARGETS for z in board.zones)
    assert not any(t.net in TARGETS for t in board.arcs)


def assemble(board):
    verify(board)
    layers=board.copper_layers
    tracks=[t for t in board.tracks if t.net in TARGETS]
    pads=[p for p in board.pads()if p.net in TARGETS or p.id in GND]
    vias=[v for v in board.vias if v.net in TARGETS]
    via_map={f'via{v.x},{v.y}':v for v in vias}
    labels={p.id:p for p in pads}|via_map
    assert len(labels)==len(pads)+len(vias)
    assert all(list(p.layers)==layers and p.drill for p in labels.values())
    # Group edges by the fault that removes them. A barrel can split between any two foils.
    edges=[]
    def join(a,b,*keys):edges.append((a,b,set(keys)))
    for name,p in labels.items():
        for j,(u,v)in enumerate(zip(layers,layers[1:])):
            join((name,u),(name,v),'pad/'+name,'barrel/'+name,f'split/{name}/{j}')
        if name not in via_map:
            # Credit the solder side only. No conduction through a component body or lead to the far face.
            join(name,(name,'B.Cu'),'pad/'+name,'lead/'+name)
    # Plane witnesses in return_check establish these contacts independently without the ground tracks.
    for layer in ['In1.Cu','In6.Cu']:
        for name in GND:join((name,layer),layer,'pad/'+name,'plane/'+layer)
    # Treat a deleted track as a full segment loss. All contact at a plated land uses its annulus.
    for n in TARGETS:
        group={k:p for k,p in labels.items()if p.net==n}
        holes=union_all([Point(p.x,p.y).buffer(p.drill/2)for p in group.values()])
        lands=union_all([p.geom for p in group.values()])
        by_layer=defaultdict(list)
        for t in tracks:
            if t.net!=n:continue
            tag=trace_id(t)
            cut=t.geom.difference(holes)
            for k,p in group.items():
                if cut.intersection(p.geom).area>1e-7:
                    join(tag,(k,t.layer),'trace/'+tag,'pad/'+k)
            outside=t.geom.difference(lands)
            # No continuous segment may jump a missing pad.
            assert sum(1 for part in getattr(outside,'geoms',[outside])if part.area>1e-7)<=1,tag
            for key,shape in by_layer[t.layer]:
                if outside.intersection(shape).area>1e-7:join(tag,key,'trace/'+tag,'trace/'+key)
            by_layer[t.layer].append((tag,outside))
    return edges,tracks,labels


def assess(edges,fault):
    graph=defaultdict(set)
    for src,dst,names in edges:
        if not names.isdisjoint(fault):continue
        graph[src].add(dst);graph[dst].add(src)
    def connected(a,b):
        seen=set()
        pending=[a]
        while pending:
            u=pending.pop()
            if u==b:return True
            if u in seen:continue
            seen.add(u)
            pending.extend(graph[u]-seen)
        return False
    result={}
    for cap in CANS:
        retained=[]
        for row in ROWS:
            if any('body/'+r in fault for r in row):continue
            if (connected(cap+'.1',row[0]+'.1')and connected(cap+'.2',row[-1]+'.2')and
                all(connected(a+'.2',b+'.1')for a,b in zip(row,row[1:]))):retained.append(row[0])
        result[cap]=retained
    return result


def analyze(board):
    edges,tracks,labels=assemble(board)
    healthy=assess(edges,set())
    assert healthy=={cap:['R501','R546']for cap in CANS}
    trials={}
    def evaluate(category,names):
        trials[category]={name:assess(edges,{category+'/'+name})for name in names}
    evaluate('trace',[trace_id(t)for t in tracks])
    evaluate('pad',sorted(labels))
    evaluate('barrel',sorted(labels))
    evaluate('lead',sorted(BANK))
    evaluate('body',sum(ROWS,[]))
    evaluate('plane',['In1.Cu','In6.Cu'])
    evaluate('split',[f'{k}/{j}'for k in sorted(labels)for j in range(7)])
    summary={}
    for key,items in trials.items():
        summary[key]=dict(total=len(items),
            both_own=sum(all(ROWS[j][0]in paths[c]for j,c in enumerate(CANS))for paths in items.values()),
            lost=[name for name,paths in items.items()if not all(paths.values())],
            both_lost=[name for name,paths in items.items()if not any(paths.values())])
    return dict(healthy=healthy,summary=summary,trials=trials)
