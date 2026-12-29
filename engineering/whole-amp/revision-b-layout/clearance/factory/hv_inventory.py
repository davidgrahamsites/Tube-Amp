"""Project actual copper, including pads, vias, traces and filled planes, on adjacent layers."""
from collections import defaultdict
from contextlib import nullcontext
import argparse
from pathlib import Path
from shapely.geometry import box
from shapely.ops import unary_union
from shapely import STRtree
from hv_source import BASE, WINDOW, HV_LEVELS, REF, RESULT, baseline, entry, read, sha, spread_build


def features(board):
    for pad in board.pads():
        if pad.kind=="np_thru_hole":
            continue
        for layer in pad.layers:
            yield layer,pad.net or ("NC."+pad.id),"pad",pad.geom
    for via in board.vias:
        for layer in via.layers:
            yield layer,via.net,"via",via.geom
    for edge in board.tracks+board.arcs:
        yield edge.layer,edge.net,"trace",edge.geom
    for zone in board.zones:
        for layer,shape in zone.fills.items():
            if zone.net:
                yield layer,zone.net,"zone",shape


def groups(board):
    data = {k:defaultdict(list) for k in board.copper_layers}
    for layer,net,kind,geom in features(board):
        assert layer in data
        if geom.area:
            data[layer][net,kind].append(geom)
    return {key:{name:unary_union(segs) for name,segs in items.items()} for key,items in data.items()}


def summary(shape):
    def pieces(g):
        if g.geom_type=="Polygon":
            yield g
        elif hasattr(g,"geoms"):
            for p in g.geoms:
                yield from pieces(p)
    return [dict(area_mm2=round(p.area,7),bounds_mm=[round(x,5) for x in p.bounds])
            for p in sorted(pieces(shape),key=lambda t:t.bounds) if p.area>1.e-8]


def adjacent(board,copper):
    levels = entry("power")
    critical = {n for n,r in levels.items() if r["level"] in HV_LEVELS}
    assert {"HV_A","HV_B","HV_MID_A","HV_MID_B","B_RECT","B_RAW","B_SCREEN"}<=critical
    scope = box(*WINDOW)
    answer = []
    for sep in board.stackup.dielectrics:
        a,b = sep.above,sep.below
        left,right = copper[a],copper[b]
        names = list(right)
        index = STRtree(list(right.values()))
        for (n,kind),shape in left.items():
            for j in index.query(shape,predicate="intersects"):
                net,typ = names[j]
                if n==net or not ({n,net}&critical):
                    continue
                common = shape.intersection(right[net,typ])
                if common.area<=1.e-8:
                    continue
                local = common.intersection(scope)
                answer.append(dict(upper=[a,n,kind],lower=[b,net,typ],
                    thickness_mm=round(sep.thickness_mm,6),area_mm2=round(common.area,7),
                    local_mm2=round(local.area,7),pieces=summary(common)))
    return sorted(answer,key=lambda r:(r["upper"],r["lower"]))


def inventory(board):
    records = adjacent(board,groups(board))
    return dict(reference=BASE,manifest=sha(REF/"thermal-inputs.json"),board_mm=list(WINDOW),
        levels=sorted(HV_LEVELS),pairs=records,local_pairs=sum(r["local_mm2"]>0 for r in records),
        limits=["Distinct net pairs only. A shared pad and track may describe the same projection.",
                "No side fields or buried copper manufacturing tolerances."],release=False,hardware_verified=False)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--checked-board",type=Path)
    cli.add_argument("--record",action="store_true")
    args = cli.parse_args()
    acquire = nullcontext((args.checked_board,None)) if args.checked_board else spread_build.build(False)
    with acquire as (path,_):
        study = inventory(baseline(path))
    target = RESULT/"inventory.json"
    if args.record:
        spread_build.save(target,study)
    assert read(target)==study
    print(len(study["pairs"]),"board pairs",study["local_pairs"],"in the selected region")
    for r in study["pairs"]:
        if r["local_mm2"]>0:
            print(*r["upper"],*r["lower"],r["thickness_mm"],r["local_mm2"])

