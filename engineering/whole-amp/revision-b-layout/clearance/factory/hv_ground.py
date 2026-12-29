"""Inspect the two local windows. No current or temperature solve is made here."""
from hashlib import sha256
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep
from hv_source import REF, read, sha
from hv_plan import CLEAR, windows


def components(shape):
    if shape.geom_type=="Polygon":
        yield shape
    elif hasattr(shape,"geoms"):
        for p in shape.geoms:
            yield from components(p)


def fills(board):
    return {(layer,z.net):poly for z in board.zones if z.net for layer,poly in z.fills.items()}


def fill_hashes(parts):
    return {layer+"/"+net:sha256(shape.normalize().wkb).hexdigest() for (layer,net),shape in parts.items()}


def islands(plane,board):
    contacts = {p.id:p.geom for p in board.pads() if p.net=="GND" and "In6.Cu" in p.layers}
    contacts.update({"via "+str(i):v.geom for i,v in enumerate(board.vias)
                     if v.net=="GND" and "In6.Cu" in v.layers})
    rows = []
    for region in components(plane):
        if region.area<1.e-8:
            continue
        sites = sorted(k for k,shape in contacts.items() if region.intersects(shape))
        assert sites,"Ground fragment has no direct contact"
        rows.append(dict(area_mm2=round(region.area,5),direct_contacts=len(sites),
                         bounds_mm=[round(v,4) for v in region.bounds]))
    return sorted(rows,key=lambda d:d["area_mm2"])


def old_tiles(removed):
    raw = read(REF/"power-plane.json")
    group = raw["group"]
    assert group["full_plane"] and group["grid_mm"]==.075
    assert (group["source"],group["sink"])==("J1107.1","C29.2")
    assert read(REF/"power-foil.json")["tile_mm"]==.5
    low,top,right,bottom = removed.bounds
    notched = prep(removed)
    covered = []
    for k,i,j,w in group["tile_W"]:
        if k!=6 or not (low-.5<=i*.5<=right and top-.5<=j*.5<=bottom):
            continue
        if notched.intersects(box(.5*i,.5*j,.5*i+.5,.5*j+.5)):
            covered.append(w)
    fraction = sum(covered)/group["watts"]
    return dict(input_hash=sha(REF/"power-plane.json"),nominal_test_A=group["calculation_A"],
                from_pad=group["source"],to_pad=group["sink"],total_W=group["watts"],
                old_W_on_intersecting_tiles=sum(covered),retained_tiles_touching_cut=len(covered),
                fraction=fraction, omitted_fraction=group["omitted_fraction"],
                old_loss_fraction_upper=fraction+max(0.,group["omitted_fraction"]),
                limit="This screens old loss on tiles touching removed ground. It cannot predict the changed return.")


def study(before,after):
    original,changed = fills(before),fills(after)
    a,b = fill_hashes(original),fill_hashes(changed)
    assert len(a)==len(b)==5 and [key for key in a if a[key]!=b[key]]==["In6.Cu/GND"]
    old,new = (f["In6.Cu","GND"] for f in (original,changed))
    all_removed,added = old.difference(new),new.difference(old)
    # KiCad requantizes a few vertices at remote arcs. Keep their areas and loss
    # screen separately so they cannot set the distance to a physical window.
    removed = unary_union([p for p in components(all_removed) if p.area>=.0001])
    tiny = all_removed.area-removed.area
    assert 0<removed.area<230 and added.area<.0001 and abs(tiny)<.0001,(removed.area,added.area,tiny)
    limit = box(158.,7.,205.,56.)
    assert removed.difference(limit).area<1.e-6
    cuts = {}
    for name,outline in windows().items():
        shape = Polygon(outline)
        signal = name.split()[0]
        trace = unary_union([t.geom for t in after.tracks if t.net==signal and t.layer=="In5.Cu"
                             and max(t.start[0],t.end[0])>159])
        prior = trace.intersection(old)
        assert prior.area>0
        assert prior.difference(shape).area<1.e-6
        assert trace.distance(new)>=CLEAR-.02, (name,trace.distance(new))
        cuts[name] = dict(target_spare_mm=CLEAR,envelope_mm2=shape.area,
                         prior_projection_mm2=prior.area,
                         directly_removed_mm2=shape.intersection(removed).area,
                         final_projection_mm2=trace.intersection(new).area,
                         lateral_margin_mm=trace.distance(new))
    pads = {p.id:p for p in after.pads() if p.ref in ("D3","D4","D5","D6","C29","C30","D510",
                                    "D511","J1106","J1107","R503","R440") and p.number}
    thermal = {}
    for key,p in pads.items():
        disk = Point(p.x,p.y).buffer(6.,quad_segs=48)
        thermal[key] = dict(net=p.net,pad_gap_to_removed_mm=round(p.geom.distance(removed),5),
            within_6_mm_before_mm2=round(disk.intersection(old).area,5),
            within_6_mm_after_mm2=round(disk.intersection(new).area,5))
    assert all(thermal[n]["pad_gap_to_removed_mm"]>8 for n in ("C29.2","C30.2","J1107.1"))
    hardware = [(e.id,e.geom) for e in after.pads() if e.net=="GND"]
    hardware.extend(("via "+str(i),v.geom) for i,v in enumerate(after.vias) if v.net=="GND")
    wire = [(str(t.start)+" to "+str(t.end),t.geom) for t in after.tracks
            if t.net=="GND" and t.layer=="In6.Cu"]
    nearest = lambda rows: min([[round(s.distance(removed),5),name] for name,s in rows])
    strip = box(117.,60.,216.,102.)
    unchanged = old.symmetric_difference(new).intersection(strip).area
    assert unchanged<1.e-6 and nearest(wire)[0]>5
    return dict(before=a, after=b, prior_nodes=islands(old,before), next_nodes=islands(new,after),
        old_mm2=old.area, new_mm2=new.area,removed_mm2=removed.area,added_mm2=added.area,
        all_removed_mm2=all_removed.area,sub_0001_mm2_total=tiny,
        all_old_tiles_including_slivers=old_tiles(all_removed),
        lost_percent=100*(old.area-new.area)/old.area, limits_mm=list(removed.bounds),
        nearest_ground_terminal=nearest(hardware),nearest_In6_ground_trace=nearest(wire),
        kept_strip_mm=list(strip.bounds),strip_changed_mm2=unchanged,
        cuts=cuts,pads=thermal,old_plane=old_tiles(removed))

