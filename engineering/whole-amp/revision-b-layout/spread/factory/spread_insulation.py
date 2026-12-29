"""Use checked coordinates for intra-layer gaps and adjacent-layer projections."""
import argparse
from contextlib import nullcontext
from math import hypot
from pathlib import Path
import sys

from shapely.geometry import LineString, Polygon
from spread_plan import LAYOUT, OUT as PARENT, RESULT, SOURCE, E, changes, read, sha
from spread_build import CACHE, CHECK, GEO, build,save
from projected import project
from distances import entry, distance, gap, to_trace
sys.path.insert(0,str(LAYOUT/"current"))
from adapter import load_board


def pads_and_tracks(net,k,subset,parts,vias,retained,board,policy):
    criteria = distance if k in (0,7) else gap
    level = policy[net]["level"]
    def limit(n):
        return criteria(level,policy[n]["level"] if n else "process")
    def measure(p):
        return min(to_trace(p,t) for t in subset)
    def row(name,n,d,rule):
        return [round(d-rule,5),name,n,round(d,5),rule]
    gaps = []
    for ref,part in parts.items():
        for pin,n,*p in part["pads"]:
            if net==n or (k!=0 and not p[5]):
                continue
            gaps.append(row(ref+"."+pin,n,measure(p[:5]),limit(n) if pin else 1.))
    for i,(n,x,y,w,_) in enumerate(vias):
        if n!=net:
            gaps.append(row("via "+str(i),n,measure([x,y,w,w,w/2]),limit(n)))
    for tag,j,x,y,u,v,w in retained:
        if tag==net or j!=k:
            continue
        axis = LineString([(x,y),(u,v)])
        d = min(axis.distance(LineString([(a,b),(c,e)]))-(w+h)*.5 for _,_,a,b,c,e,h in subset)
        gaps.append(row("track",tag,d,limit(tag)))
    feature = project(subset)[net,k]
    assert board.contains(feature)
    gaps.append(row("perimeter","",feature.distance(board.exterior),policy[net]["air"]))
    gaps.sort()
    assert gaps[0][0]>=0, (net,k,gaps[0])
    return gaps[:4]


def assembled(plan):
    routes = read(E/"power-routing.json")
    return [s for i,s in enumerate(routes["tracks"]) if i not in plan["remove_track_indices"]]+plan["tracks"]


def adjacent_zones(paths,board):
    output = {}
    for (n,k),shape in project(paths).items():
        layers = []
        for zone in board.zones:
            for key,fill in zone.fills.items():
                if abs(board.copper_layers.index(key)-k)!=1 or not zone.net:
                    continue
                layers.append(dict(adjacent=key,net=zone.net,
                    area_mm2=round(shape.intersection(fill).area,6), plan_gap_mm=round(shape.distance(fill),6)))
        output[n+"/"+board.copper_layers[k]]=layers
    return output


def through_pairs(changed,all_tracks,names):
    results = []
    against = project(all_tracks)
    for (n,k),shape in project(changed).items():
        for (net,j),other in against.items():
            if n==net or not shape.intersects(other):
                continue
            region = shape.intersection(other)
            assert abs(j-k)>1
            lower,upper = sorted(((j,net),(k,n)))
            pair = [upper[1]+"/"+names[upper[0]], lower[1]+"/"+names[lower[0]]]
            results.append(dict(pair=pair,area_mm2=round(region.area,5),
                bounds_mm=[round(x,5) for x in region.bounds]))
    return sorted({tuple(r["pair"]):r for r in results}.values(), key=lambda r:r["pair"])


def evaluate(path,checks):
    assert path.resolve().is_relative_to(CACHE.resolve())
    assert sha(path)==checks["audit"]["board_hash"]
    board = load_board(path)
    geom = read(GEO)
    assert geom["pcb_hash"]==sha(path)
    perimeter = Polygon(geom["outline"])
    policy = entry("power")
    raw = read(E/"power-routing.json")
    old,new,plan = changes()
    routes = assembled(plan)
    assert checks["removed"]==old and checks["added"]==new
    assert len(routes)==checks["audit"]["copper"]["tracks"]
    layers = geom["layers"]
    clearances = {}
    for n,k in project(new):
        active = [t for t in new if t[:2]==[n,k]]
        clearances[n+"/"+layers[k]] = pads_and_tracks(n,k,active,geom["parts"],raw["vias"],routes,perimeter,policy)
    old_fill = adjacent_zones(old,board)
    new_fill = adjacent_zones(new,board)
    areas = {name:sum(p["area_mm2"] for p in rows) for name,rows in new_fill.items()}
    assert [n for n,v in areas.items() if v>0]==["B_RECT/In5.Cu"]
    assert abs(areas["B_RECT/In5.Cu"]-sum(p["area_mm2"] for p in old_fill["B_RECT/In5.Cu"]))<1.e-5
    mid = {}
    for n,k,x,y,u,v,w in new:
        if n.startswith("HV_MID_") and k==0:
            mid[n] = dict(width_mm=w, length_mm=round(hypot(x-u,y-v),5),
                face_area_mm2=round(project([[n,k,x,y,u,v,w]])[n,k].area,5),
                front_back_layers=sorted(t[1] for t in new if t[0]==n))
    totals = through_pairs(new,routes,layers)
    return dict(pcb_hash=sha(path),per_net_spare_mm=clearances,
        columns=["spare","neighbor","net","actual_mm","required_mm"],
        through_trace_pairs=totals, previous_adjacent_fills=old_fill, adjacent_fills=new_fill,
        midpoint=mid, limitations=["Trace and zone projections use nominal tracks on the checked board.",
          "Adjacent-plane comparison uses unchanged fill digests. No laminate or component approval."],
        hardware_verified=False,release=False)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--record",action="store_true")
    cli.add_argument("--checked-board",type=Path)
    args = cli.parse_args()
    obtain = nullcontext((args.checked_board,read(CHECK))) if args.checked_board else build(False)
    with obtain as (path,receipt):
        record = evaluate(path,receipt)
    out = RESULT/"spacing.json"
    if args.record:
        save(out,record)
    assert read(out)==record
    print(record["through_trace_pairs"])

