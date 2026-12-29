"""Verify changed net geometry and quantify the two circular board cutouts."""
import argparse
from pathlib import Path
from collections import Counter
from math import pi,hypot
from shapely.geometry import Point,Polygon
from vent_sources import (AUDIT,BASE,CHANGED,E,GEO,HERE,OUT,TARGET,actual,candidate,digest,
                          load_trial,materialize,pinned,read,sha,version,write)

RECORD = OUT/"copper.json"


def endpoints(board):
    return {p.id:p.net for p in board.pads() if p.net and not p.net.startswith("unconnected-(")}


def audit_holes(board,geo):
    outer = Polygon(geo["outline"])
    assert Polygon(board.edge.exterior).symmetric_difference(outer).area<1.e-6
    holes = sorted([Polygon(q) for q in board.edge.interiors],key=lambda q:q.centroid.x)
    assert len(holes)==2 and geo["edge_circles"]==read(AUDIT)["edge_circles"]
    features = [(p.net,p.id,p.geom,p.layers) for p in board.pads() if p.kind!="np_thru_hole"]
    features.extend((v.net,"via",v.geom,v.layers) for v in board.vias)
    features.extend((t.net,f"{t.start} to {t.end}",t.geom,[t.layer]) for t in board.tracks+board.arcs)
    features.extend((q.net,"fill",shape,[layer]) for q in board.zones for layer,shape in q.fills.items() if q.net)
    rows = []
    for region,(x,y,radius) in zip(holes,geo["edge_circles"],strict=True):
        assert radius==2 and hypot(region.centroid.x-x,region.centroid.y-y)<.001
        assert abs(region.area-pi*radius**2)<.1
        center = Point(x,y)
        sides = {}
        for layer in board.copper_layers:
            options = [(center.distance(shape)-radius,net,identity)
                       for net,identity,shape,layers in features if layer in layers]
            gap,net,item = min(options)
            assert gap>0,(layer,gap,net,item)
            sides[layer] = dict(gap_mm=round(gap,6),net=net,feature=item)
        rows.append(dict(center_mm=[x,y],nominal_radius_mm=radius,
                         area_analytic_mm2=pi*radius**2,area_in_reader_mm2=region.area,
                         reader_center_mm=[region.centroid.x,region.centroid.y],nearest=sides))
    return rows


def audit(path):
    before = pinned()
    original = actual("main")
    new = load_trial(path)
    a,b = digest(original),digest(new)
    assert set(a)==set(b) and len(a)==88
    changed = sorted(n for n in a if a[n]!=b[n])
    assert changed==list(CHANGED),changed
    assert original.stackup==new.stackup and len(original.edge.interiors)==0
    assert Polygon(new.edge.exterior).equals(original.edge)
    first,last = endpoints(original),endpoints(new)
    assert first.items()<=last.items()
    additions = {k:last[k] for k in sorted(last.keys()-first.keys())}
    assert additions=={"R145.1":"DR_CF","R145.2":"GND","R146.1":"B_PRE","R146.2":"DR_P3"}
    geo = read(GEO)
    assert len(geo["parts"])==140
    assert Counter((ref+"."+p[0],p[1]) for ref,r in geo["parts"].items() for p in r["pads"] if p[1])==Counter(
            (p.id,p.net) for p in new.pads() if p.net and not p.net.startswith("unconnected-("))
    assert sum(1 for line in path.read_text().splitlines() if '(property "Value" "200k"' in line)>=4
    for ref in ("R21","R22","R145","R146"):
        tail = path.read_text().split(f'(property "Reference" "{ref}"',1)[1]
        assert tail.split('(property "Value" "',1)[1].split('"')[0]=="200k"
    vents = audit_holes(new,geo)
    assert before==pinned()
    return dict(pcb_hash=TARGET,source_hash=BASE,revision=version(),inputs=before,
                copper=dict(reference=a,trial=b,changed=changed),extra_terminals=additions,
                vents=vents,source_count=len(original.pads()),target_count=len(new.pads()),
                cases=dict(total=88,changed=8,reused=80),release=False,hardware_verified=False)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate",type=Path)
    parser.add_argument("--record",action="store_true")
    args = parser.parse_args()
    with candidate(args.candidate) as path:
        data = audit(path)
    if args.record:
        materialize()
        write(RECORD,data)
    assert read(RECORD)==data
    print("vent_geometry.py  /  88 nets",data["copper"]["changed"],flush=True)
    print("Minimum vent edge gaps in mm",
          [min(g["gap_mm"] for g in h["nearest"].values()) for h in data["vents"]])

