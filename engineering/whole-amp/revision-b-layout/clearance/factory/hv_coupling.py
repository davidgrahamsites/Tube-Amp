"""Count direct copper projections in either direction. Compare two nominal dielectric models."""
from collections import defaultdict
import json
from pathlib import Path
import re
from shapely import STRtree
from shapely.geometry import GeometryCollection
from shapely.ops import unary_union
from hv_source import BASE,RESULT,CACHE,read,sha
from hv_inspect import parser,pair,save
from hv_inventory import groups
from hv_interlayer import FOCUS
from adapter import load_board
from mesh import digest

EPSILON_0 = 8.8541878188e-12
EPSILON_R = 4.5
SCALE = EPSILON_0 * EPSILON_R * 1.e9  # pF per mm of area divided by spacing
THRESHOLD = 1.e-7


def layers(board):
    result = []
    for _,rows in groups(board).items():
        merged = defaultdict(list)
        for (net,kind),shape in rows.items():
            merged[net].append(shape)
        result.append({key:unary_union(parts) for key,parts in sorted(merged.items())})
    assert len(result)==8
    return result


def bounds(a,b):
    patches = []
    for lo,hi in zip(a,b):
        for name in ("GND","B_RAW","B_PRE","HV_A"):
            empty = GeometryCollection()
            changed = lo.get(name,empty).symmetric_difference(hi.get(name,empty))
            if changed.area>THRESHOLD:
                patches.append(changed)
    return unary_union(patches)


def occlude(a,b,between,indices,metals):
    # Same-net intermediate copper also shields the conductors in this projection model.
    visible = a.intersection(b)
    for k in between:
        for idx in indices[k].query(visible,predicate="intersects"):
            visible = visible.difference(metals[k][idx])
            if visible.area<=THRESHOLD:
                return 0.
    return visible.area


def capacitance(board,copper,impact):
    names = [list(layer.keys()) for layer in copper]
    solids = [list(layer.values()) for layer in copper]
    indices = [STRtree(foil) for foil in solids]
    eps = [q.thickness_mm for q in board.stackup.dielectrics]
    thickness = [q.thickness_mm for q in board.stackup.copper]
    assert len(eps)==7 and abs(sum(eps+thickness)-1.6)<1.e-6
    answer = []
    residual = 0.
    for i,foil in enumerate(copper):
        for j in range(i+1,len(copper)):
            gap = sum(eps[i:j])
            face = gap+sum(thickness[i+1:j])
            for net,upper in foil.items():
                for idx in sorted(indices[j].query(upper,predicate="intersects")):
                    other,lower = names[j][idx],solids[j][idx]
                    if net==other:
                        continue
                    full = bool({net,other}&FOCUS)
                    if not full:
                        # Other conductors only matter where changed copper can obscure or uncover them.
                        if not impact.intersects(upper) or not impact.intersects(lower):
                            continue
                        upper_foil = upper.intersection(impact)
                        if not upper_foil.intersects(lower):
                            continue
                    else:
                        upper_foil = upper
                    a = occlude(upper_foil,lower,range(i+1,j),indices,solids)
                    b = occlude(lower,upper_foil,range(j-1,i,-1),indices,solids)
                    residual = max(residual,abs(a-b))
                    assert abs(a-b)<1.e-6,(i,j,net,other,a,b)
                    if a<=THRESHOLD:
                        continue
                    answer.append(dict(upper=net,lower=other,from_layer=board.copper_layers[i],
                        to_layer=board.copper_layers[j],full_board=full,area_mm2=a,
                        dielectric_mm=round(gap,6),face_mm=round(face,6),
                        dielectric_pF=SCALE*a/gap,face_pF=SCALE*a/face))
    return answer,residual


def delta(old,new):
    def aggregate(rows):
        sums = defaultdict(lambda:[0.,0.,0.])
        for row in rows:
            key = tuple(sorted((row["upper"],row["lower"])))
            for i,name in enumerate(("area_mm2","face_pF","dielectric_pF")):
                sums[key][i] += row[name]
        return sums
    a,b = aggregate(old),aggregate(new)
    changes = []
    for key in sorted(set(a)|set(b)):
        difference = [y-x for x,y in zip(a[key],b[key])]
        if max(map(abs,difference))>1.e-6:
            changes.append(dict(nets=list(key),before=a[key],after=b[key],change=difference,
                                full_board=bool(set(key)&FOCUS)))
    return changes


def compare(original,updated):
    assert sha(original)==BASE
    inspection = read(RESULT/"inspection.json")
    assert sha(updated)==inspection["geometry"]["board_hash"]
    for path in (original,updated):
        assert [float(q) for q in re.findall(r"\(epsilon_r ([\d.]+)\)",path.read_text())]==[EPSILON_R]*7
    first,last = load_board(original),load_board(updated)
    assert first.stackup==last.stackup and digest(last)==inspection["copper"]
    a,b = layers(first),layers(last)
    impact = bounds(a,b)
    prior,r0 = capacitance(first,a,impact)
    other,r1 = capacitance(last,b,impact)
    changes = delta(prior,other)
    return dict(source=sha(original),target=sha(updated),epsilon_0_F_m=EPSILON_0,epsilon_r=EPSILON_R,
        source_constant="https://physics.nist.gov/cgi-bin/cuu/Value?ep0",
        source_formula="https://openstax.org/books/physics/pages/18-5-capacitors-and-dielectrics",
        columns=["area_mm2","face_pF","dielectric_pF"],full_board_signals=sorted(FOCUS),
        reversed_order_residual_mm2=max(r0,r1),changes=changes,before=prior,after=other,
        limits=["Each focus net uses its full projected area on the board.",
                "Other pairs cover only the area where copper changed.",
                "The face gap includes missing internal foil thickness. The dielectric gap omits it.",
                "Uniform nominal permittivity. No fringing, side fields, connectors, tolerance or bench data."],
        release=False,hardware_verified=False)


if __name__=="__main__":
    args = parser().parse_args()
    with pair(args) as (a,b):
        values = compare(a,b)
    dest = RESULT/"coupling.json"
    if args.record:
        save(dest,values)
    assert read(dest)==values
    print("Opposite-direction residual",values["reversed_order_residual_mm2"],"mm²")
    for r in values["changes"]:
        print(*r["nets"],*[round(r[k][1],6) for k in ("before","after","change")],"pF")

