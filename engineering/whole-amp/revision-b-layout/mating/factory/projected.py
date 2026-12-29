"""Trace projections across the stack. Excludes fills and through-hole barrels."""
import argparse
from collections import defaultdict
import json
from math import hypot, isclose
import re

from shapely.geometry import LineString
from shapely.ops import unary_union

from work import E, OUT, PLAN, SOURCE, read, sha


def projections():
    source = read(OUT / "checks.json")
    plan = read(PLAN)
    paths = read(E / "power-routing.json")
    old = read(E / "power-geometry.json")
    assert sha(PLAN)==source["inputs"][PLAN.name]
    assert source["inputs"][SOURCE.name]==sha(SOURCE)==old["pcb_hash"]
    assert sha(E / "power-routing.json")==plan["routing"]
    copper = source["audit"]["copper"]
    original = [x for i,x in enumerate(paths["tracks"]) if i not in plan["remove_track_indices"]]
    assert len(original)+len(plan["tracks"])==copper["tracks"]
    return source,plan,original


def project(segments):
    edges = defaultdict(list)
    for net,layer,x,y,u,v,w in segments:
        shape = LineString([(x,y),(u,v)]).buffer(.5*w,quad_segs=32)
        edges[net,layer].append(shape)
    return {key:unary_union(pieces) for key,pieces in edges.items()}


def run(source,plan,original):
    layers = source["audit"]["copper"]["layers"]
    stack = SOURCE.read_text().split("(stackup",1)[1].split("(copper_finish",1)[0]
    insulation = [float(z) for z in re.findall(
        r'\(layer "dielectric [0-9]+"\s+\(type "[^"]+"\)\s+\(thickness ([0-9.]+)\)', stack)]
    assert len(insulation) == len(layers)-1 == 7
    old = project(original)
    changed = project(plan["tracks"])
    shared = defaultdict(list)
    for (n,i), shape in changed.items():
        for record in (old,changed):
            for (net,j), oppose in record.items():
                if n==net or (record is changed and i>j):
                    continue
                if not shape.intersects(oppose):
                    continue
                assert i != j, (n,net,i)
                area = shape.intersection(oppose)
                if area.area <= 1.e-8:
                    continue
                key = (n,i,net,j) if i<j else (net,j,n,i)
                shared[key].append(area)
    crossings = []
    for (n,i,net,j), list_of_shapes in sorted(shared.items()):
        common = unary_union(list_of_shapes)
        crossings.append(dict(upper=[n,layers[i]], lower=[net,layers[j]],
             projected_area_mm2=round(common.area,6), box_mm=[round(k,5) for k in common.bounds],
             adjacent_insulator_mm=insulation[i] if j==i+1 else None))
    adjacent = [p for p in crossings if p["adjacent_insulator_mm"] is not None]
    assert [p["lower"][0] for p in adjacent] == ["B_RECT","B_SCREEN"]
    assert all(p["upper"]==["B_RAW","In4.Cu"] and p["adjacent_insulator_mm"] == .18 for p in adjacent)
    for p,(x,y) in zip(adjacent,((176.6,31.4),(186.6,48.25))):
        a,b,c,d = p["box_mm"]
        assert isclose((a+c)/2,x) and isclose((b+d)/2,y)
    length = defaultdict(float)
    for n,i,x,y,u,v,w in plan["tracks"]:
        length[n+" / "+layers[i]+" / "+str(w)] += hypot(u-x,v-y)
    return dict(pcb_sha256=source["audit"]["board_hash"], trial_sha256=sha(PLAN),
                changed_length_mm={n:round(v,5) for n,v in length.items()},
                through_dielectric_mm=insulation, projections=crossings,
                excludes=["zones", "pads", "vias", "mounting metal", "material tolerances"],
                hardware_verified=False,release=False)


if __name__ == "__main__":
    from copper_view import map_svg
    cli = argparse.ArgumentParser()
    cli.add_argument("--record",action="store_true")
    options = cli.parse_args()
    source,plan,original = projections()
    checks = run(source,plan,original)
    data = read(OUT / "power-geometry.json")
    assert data["pcb_hash"] == checks["pcb_sha256"]
    for name,text in [("trace-projections.json",json.dumps(checks,indent=2)+"\n"),
                      ("routes.svg",map_svg(data,plan,original))]:
        if options.record:
            (OUT/name).write_text(text)
        else:
            assert (OUT/name).read_text()==text
    print(len(checks["projections"]),"pairs")
    print([r for r in checks["projections"] if r["adjacent_insulator_mm"] is not None])

