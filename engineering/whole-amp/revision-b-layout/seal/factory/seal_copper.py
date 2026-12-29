"""Measure each maximum case disc, its slot and the surrounding conductors in millimeters."""
from dataclasses import dataclass
from math import hypot,pi
from shapely import STRtree
from shapely.geometry import Point,Polygon,LineString,box
from shapely.ops import nearest_points,unary_union
from seal_inputs import CENTERS,RADIUS

RESOLUTION = 128
OWN = {"B_RAW","GND"}
FACES = ("F.Cu","B.Cu")


@dataclass
class Feature:
    kind: str
    identifier: str
    net: str
    layers: list
    geom: object


def pad_shape(p):
    if p.ref in CENTERS and not p.number:
        return LineString([(p.x-4.85,p.y),(p.x+4.85,p.y)]).buffer(.65,quad_segs=RESOLUTION)
    if p.ref in CENTERS and p.number=="1":
        return box(p.x-1.75,p.y-1.75,p.x+1.75,p.y+1.75).buffer(.25,quad_segs=RESOLUTION)
    if p.shape in ("circle","oval") and p.size[0]==p.size[1]:
        return Point(p.x,p.y).buffer(p.size[0]/2,quad_segs=RESOLUTION)
    return p.geom


def features(board):
    assert len(board.copper_layers)==8 and len(board.arcs)==0
    for p in board.pads():
        if p.kind!="np_thru_hole":
            yield Feature("pad",p.id,p.net,p.layers,pad_shape(p))
    for i,t in enumerate(board.tracks):
        name = f"{t.layer} {t.start} to {t.end} w={t.width}"
        yield Feature("track",name,t.net,[t.layer],
                      LineString([t.start,t.end]).buffer(t.width/2,quad_segs=RESOLUTION))
    for i,v in enumerate(board.vias):
        shape = Point(v.x,v.y).buffer(v.diameter/2,quad_segs=RESOLUTION)
        yield Feature("via",f"({v.x}, {v.y}) d={v.diameter}",v.net,v.layers,shape)
    for z in board.zones:
        for layer,shape in z.fills.items():
            if z.net:
                yield Feature("fill",layer+" "+z.net,z.net,[layer],shape)


def basics():
    # Pad 1 is a rounded 4 mm square. Pad 2 is a 4 mm circle. Remove the two holes.
    pos = 4*4-(4-pi)*.25**2-pi
    neg = 4*pi-pi
    d1 = hypot(5.5-1.75,5-1.75)-.25
    d2 = hypot(5.5,5)-2
    return dict(case_radius_mm=RADIUS,drill_diameter_mm=2.,terminal_pitch_mm=10.,
        direct_land_gap_mm=6.,slot_size_mm=[11.,1.3],land_to_slot_mm=2.35,
        slot_open_mm2=(11.-1.3)*1.3+pi*.65**2,
        land_exposed_mm2=[pos,neg],land_sum_mm2=pos+neg,
        projected_slot_tip_to_lands_mm=[d1,d2],flat_face_detour_lower_bound_mm=d1+d2,
        power_rule_clearance_mm=5.5,power_rule_creepage_mm=8.)


def check_contours(native,name,disc,lands,slot):
    def fetch(layer):
        polygons = [Polygon(p["outer"],p["holes"]) for p in native["geometry"][layer]["nearby"]]
        return [p for p in polygons if p.intersects(disc)]
    copper = fetch(name)
    mask = fetch(name.replace(".Cu",".Mask"))
    assert len(copper)==2 and len(mask)==3
    assert all(disc.contains(q) for q in copper+mask)
    metal = unary_union(copper)
    open_mask = unary_union(mask)
    assert metal.symmetric_difference(lands).area<.10
    assert open_mask.symmetric_difference(lands.union(slot)).area<.12
    assert not metal.intersects(slot)
    assert metal.difference(open_mask).area<1.e-7
    return dict(copper_outlines=len(copper),mask_outlines=len(mask),
        masked_mm2=metal.difference(open_mask).area,
        native_land_polygon_mm2=metal.area,native_mask_polygon_mm2=open_mask.area,
        land_difference_from_fine_outline_mm2=metal.symmetric_difference(lands).area,
        slot_overlapped_by_copper=False)


def location(geom):
    return [round(v,6) for v in geom.coords[0]]


def distance(origin,feature,offset):
    here,there = nearest_points(origin,feature.geom)
    return dict(id=feature.identifier,kind=feature.kind,layers=feature.layers,net=feature.net,
                gap_mm=round(here.distance(there)-offset,6),nearest_copper_mm=location(there),
                reference_xy_mm=location(here))


def closest(origin,items,offset=0.):
    if not items:
        return None
    index = STRtree([p.geom for p in items])
    ties = index.query_nearest(origin,all_matches=True)
    best = items[int(min(ties))]
    return distance(origin,best,offset)


def in_layer(layer,items,disc,lands,slot):
    family = [p for p in items if layer in p.layers]
    under = [p for p in family if p.geom.intersects(disc) and disc.intersection(p.geom).area>1.e-7]
    assert not any(p.net not in OWN or p.kind in ("pad","via") for p in under)
    if layer in FACES:
        assert not under
    result = dict(extra_foil_mm2=0.,items=[],net_areas={},slot_to_nearest_extra=closest(slot,family))
    for item in under:
        piece = item.geom.intersection(disc)
        result["items"].append(dict(kind=item.kind,id=item.identifier,net=item.net,
            bounds_mm=[round(v,6) for v in piece.bounds],
            gross_under_case_mm2=round(piece.area,6),slot_gap_mm=round(item.geom.distance(slot),6)))
    for net in sorted(set(q.net for q in under)):
        footprints = {typ:unary_union([q.geom for q in under if q.net==net and q.kind==typ])
                      for typ in ("track","fill")}
        wires = footprints["track"].intersection(disc).difference(lands)
        fill = footprints["fill"].intersection(disc).difference(lands)
        combined = wires.union(fill)
        assert combined.disjoint(slot)
        result["net_areas"][net] = dict(track_mm2=round(wires.area,6),
            fill_mm2=round(fill.area,6),shared_mm2=round(wires.intersection(fill).area,6),
            unique_mm2=round(combined.area,6))
        result["extra_foil_mm2"] += combined.area
    result["extra_foil_mm2"] = round(result["extra_foil_mm2"],6)
    return result


def inspect(board,native,segs,ref):
    x,y = CENTERS[ref]
    center = Point(x,y)
    disc = center.buffer(RADIUS,quad_segs=512)
    native_pads = native["parts"]
    pads = {q.number:q for q in board.pads() if q.ref==ref}
    assert set(pads)=={"","1","2"}
    for no,dy in (("",0.),("1",-5.),("2",5.)):
        key = ref+"."+(no or "slot")
        p = pads[no]
        assert hypot(p.x-x,p.y-y-dy)<1.e-6
        assert native_pads[key]["xy_mm"]==[p.x,p.y]
        if no:
            assert sorted(p.layers)==sorted(board.copper_layers)
    plus,minus,slot = (pad_shape(pads[n]) for n in ("1","2",""))
    lands = plus.union(minus)
    assert abs(plus.distance(minus)-6.)<1.e-6
    assert all(abs(t.distance(slot)-2.35)<1.e-6 for t in (plus,minus))
    assert abs(lands.area-2*pi-basics()["land_sum_mm2"])<.0005
    contours = {side:check_contours(native,side,disc,lands,slot) for side in FACES}
    nonself = [p for p in segs if not (p.kind=="pad" and p.identifier in (ref+".1",ref+".2"))]
    surface = [p for p in nonself if any(layer in FACES for layer in p.layers)]
    inner = [p for p in nonself if not any(layer in FACES for layer in p.layers)]
    selections = dict(other_surface_pad=[p for p in surface if p.kind=="pad"],
        different_surface_net=[p for p in surface if p.net not in OWN],
        external_track=[p for p in surface if p.kind=="track"],
        external_fill=[p for p in surface if p.kind=="fill"],
        via=[p for p in nonself if p.kind=="via"],other_inner_net=[p for p in inner if p.net not in OWN],
        other_net_all_layers=[p for p in nonself if p.net not in OWN])
    outside = {k:closest(center,items,RADIUS) for k,items in selections.items()}
    assert all(row is None or row["gap_mm"]>0 for row in outside.values())
    layers = {layer:in_layer(layer,nonself,disc,lands,slot) for layer in board.copper_layers}
    near = [distance(center,p,RADIUS) for p in surface if p.geom.distance(center)<RADIUS+5]
    others = {key:closest(land,[p for p in surface if p.net!=own]) for key,land,own in
              (("positive",plus,"B_RAW"),("negative",minus,"GND"))}
    return dict(center_mm=list(CENTERS[ref]),native_contours=contours,layers=layers,
        gaps_from_case_edge=outside,nearby_external=near,other_surface_connections_from_land=others,
        slot_nearest_foil=closest(slot,nonself),slot_nearest_raw=closest(slot,[p for p in nonself if p.net=="B_RAW"]),
        slot_nearest_ground=closest(slot,[p for p in nonself if p.net=="GND"]))


def evaluate(board,native):
    raw = list(features(board))
    results = {k:inspect(board,native,raw,k) for k in CENTERS}
    assert len(board.vias)==79 and native["board_via_tent"]==[True,True]
    assert native["mask_margin_mm"]==0 and native["exit"]==0
    header = {k:v for k,v in native.items() if k!="geometry"}
    header["polygon_counts"] = {k:v["count"] for k,v in native["geometry"].items()}
    return dict(native=header,layers=list(board.copper_layers),track_count=len(board.tracks),
                via_count=len(board.vias),capacitors=results)

