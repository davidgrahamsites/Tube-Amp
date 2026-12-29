"""Screen one four-segment alternative without changing the checked files."""
import argparse
import json
import re
from math import hypot, isclose
from shapely.geometry import LineString, Polygon
from distances import entry, gap, to_trace
from projected import projections, project
from work import E, OUT, SOURCE, read, sha


def screen():
    _,plan,original = projections()
    g = read(OUT / "power-geometry.json")
    old = [t for t in plan["tracks"] if t[0]=="B_RAW"][-4:]
    points = [(184.6,56.6),(187.4,53.8),(187.4,34.2),(184.6,31.4),(166.4,31.4)]
    route = [["B_RAW",3,*a,*b,.9] for a,b in zip(points,points[1:])]
    assert old[0][2:4]==route[0][2:4] and old[-1][4:6]==route[-1][4:6]
    rest = original+[t for t in plan["tracks"] if t not in old]
    assert len(rest)+len(route)==1011
    shape = project(route)["B_RAW",3]
    policy = entry("power")
    def clearance(n):
        return gap("bulk",policy[n]["level"] if n else "process")
    checked = []
    for ref,part in g["parts"].items():
        for pin,net,*v in part["pads"]:
            if net=="B_RAW" or not v[5]:
                continue
            required = clearance(net) if pin else 1.
            d = min(to_trace(v[:5],t) for t in route)
            checked.append((round(d-required,6),ref+"."+pin,net,d,required))
    for i,(net,x,y,diameter,_) in enumerate(read(E/"power-routing.json")["vias"]):
        if net=="B_RAW":
            continue
        d = min(to_trace([x,y,diameter,diameter,.5*diameter],t) for t in route)
        checked.append((round(d-clearance(net),6),"via "+str(i),net,d,clearance(net)))
    for (net,k),other in project(rest).items():
        if net=="B_RAW":
            continue
        if k==3:
            d = round(shape.distance(other),6)
            checked.append((round(d-clearance(net),6),"track",net,d,clearance(net)))
        if k in (2,3,4):
            assert shape.disjoint(other)
    assert min(checked)[0]>.55
    board = Polygon(g["outline"])
    assert board.contains(shape) and board.exterior.distance(shape)>5.5
    planes = []
    for block in SOURCE.read_text().split("\n\t(zone\n")[1:]:
        meta = block.split("(filled_polygon",1)[0]
        layer = re.search(r'\(layer "In([234]).Cu"\)',meta)
        if not layer:
            continue
        net = re.search(r'\(net "([^"]+)"\)',meta)[1]
        xy = [(float(x),float(y)) for x,y in re.findall(r"\(xy ([\d.]+) ([\d.]+)\)",meta)]
        face = Polygon(xy)
        assert face.is_valid and shape.distance(face)>5.5
        planes.append(dict(net=net,layer=int(layer[1]),min_X_mm=min(x for x,y in xy),
                           edge_gap_mm=round(shape.distance(face),6)))
    assert {p["net"] for p in planes}=={"CTRL_RAW","+5V","+12V"}
    stack = read(OUT / "trace-projections.json")
    t = sum(stack["through_dielectric_mm"][3:5])
    assert isclose(t,.43)
    def length(p):
        return round(sum(hypot(a-c,b-d) for n,i,a,b,c,d,w in p),6)
    return dict(checked_board=stack["pcb_sha256"], alternative=route, replaced=old,
                original_length_mm=length(old), alternate_length_mm=length(route), layers_3_to_5_mm=t,
                nearest_by_spare_mm=sorted(checked)[:6], columns=["spare","feature","net","gap","limit"],
                adjacent_trace_overlaps=0, nearby_planes=planes, new_vias=0,
                limits="Plan geometry only. Repeat refill, native checks, loss, insulation and temperature studies.",
                hardware_verified=False, release=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--record",action="store_true")
    args = cli.parse_args()
    data = screen()
    path = OUT / "alternative.json"
    if args.record:
        path.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")
    assert json.loads(json.dumps(data))==read(path)
    print(data["nearest_by_spare_mm"][:3], data["nearby_planes"])

