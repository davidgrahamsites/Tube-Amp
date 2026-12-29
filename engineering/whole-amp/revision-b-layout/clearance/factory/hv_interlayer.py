"""Compare complete adjacent overlaps and the local projections beyond the next foil."""
from collections import defaultdict
from hashlib import sha256
import re
from shapely.geometry import box,Polygon
from shapely.ops import unary_union
from hv_source import WINDOW,REF,RESULT,read,sha,entry,E
from hv_plan import changeset
from hv_inventory import adjacent,groups,summary
from spread_insulation import pads_and_tracks,assembled

FOCUS = {"B_RECT","B_SCREEN","B_RAW","B_PRE","HV_A","HV_B","HV_MID_A","HV_MID_B"}


def skeleton(path):
    # All footprint, mask, drill, via, rule settings, marking and outline data remain.
    records = re.sub(r"\n\t\((?:segment|zone)\b.*?\n\t\)","",path.read_text(),flags=re.S)
    return sha256(records.encode()).hexdigest()


def direct(board,features):
    foil = board.copper_layers
    gaps = [r.thickness_mm for r in board.stackup.dielectrics]
    assert len(gaps)==7
    crop = box(*WINDOW)
    hits = []
    for i,left in enumerate(foil):
        for (name,kind),shape in features[left].items():
            if name not in FOCUS or kind!="trace":
                continue
            local = crop.intersection(shape)
            if local.is_empty:
                continue
            for j,right in enumerate(foil):
                if i==j:
                    continue
                for (other,typ),prop in features[right].items():
                    if other==name or (other in FOCUS and typ=="trace" and i>j):
                        continue
                    if not local.intersects(prop):
                        continue
                    contact = local.intersection(prop)
                    u,v = sorted([i,j])
                    # Subtract intervening foil before calling this a direct projection.
                    for layer in foil[u+1:v]:
                        for middle in features[layer].values():
                            if contact.intersects(middle):
                                contact = contact.difference(middle)
                            if contact.area<1.e-8:
                                break
                        if contact.area<1.e-8:
                            break
                    if contact.area>1.e-8:
                        hits.append(dict(trace=[name,left],opposite=[other,right,typ],
                            thickness_mm=round(sum(gaps[u:v]),5),area_mm2=round(contact.area,7),
                            fragments=summary(contact)))
    return sorted(hits,key=lambda r:(r["trace"],r["opposite"]))


def measure(oldpath,path,prior,board):
    before,after = groups(prior),groups(board)
    assert skeleton(oldpath)==skeleton(path),"Non-track or non-zone board elements changed"
    original = read(RESULT/"inventory.json")["pairs"]
    assert adjacent(prior,before)==original
    new = adjacent(board,after)
    key = lambda r: tuple(r["upper"]+r["lower"])
    start = {key(row):row for row in original}
    end = {key(row):row for row in new}
    added = [r for k,r in end.items() if k not in start]
    larger = [r for k,r in end.items() if k in start and r["area_mm2"]>start[k]["area_mm2"]+1.e-6]
    assert not added and not larger, (added,larger)
    local = {}
    _,moves,plan = changeset()
    geometry = read(REF/"power-geometry.json")
    outline = Polygon(geometry["outline"])
    pairs = assembled(plan)
    for n,k in sorted(set((r[0],r[1]) for r in moves)):
        named = [r for r in moves if r[:2]==[n,k]]
        row = pads_and_tracks(n,k,named,geometry["parts"],read(E/"power-routing.json")["vias"],
                              pairs,outline,entry("power"))
        local[n] = dict(layer=board.copper_layers[k],minimum_spares_mm=row)
    a = after["In4.Cu"]["HV_A","trace"]
    local["HV_A"]["plus_five_plan_gap_mm"] = a.distance(after["In3.Cu"]["+5V","zone"])
    assert local["HV_A"]["plus_five_plan_gap_mm"]>5.5
    return dict(reference_hash=sha(oldpath),board_hash=sha(path),unchanged_skeleton=skeleton(path),
             controls=["vias","pads","mask openings","legends","holes","outline","stack"],
             gap_columns=["spare","feature","net","actual","limit"],
             same_layer=local,adjacent_after=new,
             eliminated=[r for k,r in start.items() if k not in end],
             reduced=[dict(before=start[k],after=r) for k,r in end.items() if r!=start[k]],
             added=added,larger=larger,focus=sorted(FOCUS),window_mm=list(WINDOW),
             direct_before=direct(prior,before),direct_after=direct(board,after))

