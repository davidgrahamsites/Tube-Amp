"""Bound direct layer moves at the existing coordinates. An unblocked segment is only a screen."""
from collections import Counter,defaultdict
from itertools import combinations
import math
from shapely import STRtree
from board import F,B


def stats(d):
    rows=[]
    for layer in d.layers:
        ts=[q for q in d.tracks if q.layer==layer]
        rows.append(dict(layer=layer,tracks=len(ts),net_count=len({t.net for t in ts}),
                   track_mm=round(math.fsum(t.core.length for t in ts),6),plane=d.planes.get(layer)))
    return rows


def exclusions(d):
    # Index centerlines, then test true edge distances. Count hard copper contact separately.
    result=defaultdict(dict)
    refs=[q.core for q in d.tracks]
    tree=STRtree(refs)
    radius=max(q.radius for q in d.tracks)
    gap=max(d.gap(a,b,False)for a,b in combinations(set(d.level),2))
    for i,t in enumerate(d.tracks):
        near=tree.query(t.core,predicate='dwithin',distance=t.radius+radius+gap+1.e-6)
        for j in sorted(int(k)for k in near if k!=i):
            u=d.tracks[j]
            if t.net==u.net:continue
            edge=t.edge(u)
            air=d.gap(t.net,u.net,False)
            if edge>=air-1.e-6:continue
            assert t.layer!=u.layer,(t.net,u.net,edge,air)
            existing=result[i].get(u.layer)
            hit=dict(other=u.net,edge_mm=round(edge,7),air_mm=air,track=u.name)
            if not existing or existing['edge_mm']>hit['edge_mm']:result[i][u.layer]=hit
    return result


def view(t):
    return dict(net=t.net,layer=t.layer,track=t.name,width_mm=t.radius*2,
                xy_mm=[list(p)for p in t.core.coords])


def test(d,pair,blocked):
    left=[l for l in d.layers if l not in pair and l not in d.planes]
    taken={l:d.planes[l]for l in pair if l in d.planes}
    candidates=[(i,t)for i,t in enumerate(d.tracks)if t.layer in pair]
    hits=[]
    for i,t in candidates:
        where=blocked.get(i,{})
        if all(l in where for l in left):
            touch=all(where[l]['edge_mm']<0 for l in left)
            hits.append(dict(**view(t),hits={l:where[l] for l in left},overlap_everywhere=touch))
    nets=sorted({t.net for _,t in candidates})
    nn=sorted({u['net']for u in hits})
    hard=[q for q in hits if q['overlap_everywhere']]
    return dict(remove=list(pair),destinations=left,plane_losses=taken,count=len(candidates),
            total_mm=round(math.fsum(t.core.length for i,t in candidates),6),nets=nets,
            no_layer=len(hits),blocked_nets=nn,overlap=len(hard),shorted_nets=sorted({u['net']for u in hard}),
            examples=hits)


def compare(d):
    blocked=exclusions(d)
    pairs=list(combinations(d.layers[1:-1],2))
    data=[test(d,k,blocked)for k in pairs]
    data.sort(key=lambda row:(len(row['plane_losses']),row['count'],row['no_layer'],row['remove']))
    return dict(layers=stats(d),tracks=len(d.tracks),vias=len(d.vias),pads=len(d.pads),
                paste_only=d.paste,planes=d.planes,trials=data)
