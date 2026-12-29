"""Plan only three trace groups and two pour exclusions over the frozen spread board."""
from collections import Counter
from uuid import NAMESPACE_URL, uuid5
from shapely.geometry import LineString
from shapely.ops import unary_union
from hv_source import REF, E, read, sha, changes, assembled
from spread_plan import block, lines, parse, SEGMENT

CLEAR = .60
LABELS = ("B_RECT In6 relief","B_SCREEN In6 relief")


def changeset():
    _,_,prior = changes()
    actual = assembled(prior)
    old = [t for t in actual if (t[0]=="B_RAW" and t[1] in (2,5))
           or (t[0]=="B_PRE" and t[1]==2 and min(t[3],t[5])>=73.75 and min(t[2],t[4])>120)
           or (t[0]=="HV_A" and t[1]==0)]
    assert Counter(t[0] for t in old)=={"B_RAW":11,"B_PRE":5,"HV_A":2}
    new = [[n,3,*p] for n,k,*p in old if n=="B_RAW"]
    new.extend(lines("HV_A",4,2.20,[(246.2,18.8),(244.8,20.2),(237.8,20.2),(230.,12.4),(230.,7.2)]))
    new.extend(lines("B_PRE",4,.60,[(127.625,96.375),(133.4,96.375),(136.15,93.625),
                                     (136.15,86.025),(131.625,81.50),(131.625,73.75)]))
    routes = read(E/"power-routing.json")
    remove = set(prior["remove_track_indices"])
    remove.update(i for i,t in enumerate(routes["tracks"]) if t in old)
    extra = [t for t in prior["tracks"] if t not in old]+new
    plan = dict(prior,remove_track_indices=sorted(remove),tracks=extra)
    assert len(assembled(plan))==1017
    return old,new,plan


def windows():
    # Place the ends inside the existing ground-free pad openings.
    # No change to tracks, via rules, footprint rules or the other planes.
    rect = [[(179.4,10.8),(174.,16.2),(174.,18.8),(176.6,21.4),(176.6,34.2),(178.2,35.8)],
            [(170.,16.2),(174.,16.2)]]
    screen = [[(171.25,52.875),(176.,52.875),(180.625,48.25),(192.5,48.25),(198.125,53.875)]]
    result = {}
    for name,paths,width in zip(LABELS,[rect,screen],[.90,.80]):
        shape = unary_union([LineString(p).buffer(CLEAR+width/2,cap_style="flat",join_style="mitre")
                            for p in paths]).normalize()
        assert shape.is_valid and shape.geom_type=="Polygon" and not shape.interiors
        result[name] = [[round(x,6),round(y,6)] for x,y in list(shape.exterior.coords)[:-1]]
    return result


def area(name,coords):
    key = uuid5(NAMESPACE_URL,"renegade/clearance/"+name)
    points = " ".join(f"(xy {x} {y})" for x,y in coords)
    return f'''
	(zone
		(layer "In6.Cu")
		(uuid "{key}")
		(name "{name}")
		(hatch edge 0.5)
		(connect_pads
			(clearance 0)
		)
		(min_thickness 0.25)
		(keepout
			(tracks allowed)
			(vias allowed)
			(pads allowed)
			(copperpour not_allowed)
			(footprints allowed)
		)
		(placement
			(enabled no)
			(sheetname "")
		)
		(fill
			(thermal_gap 0.5)
			(thermal_bridge_width 0.5)
			(island_removal_mode 0)
		)
		(polygon
			(pts
				{points}
			)
		)
	)'''


def replacement(path):
    reference = read(REF/"checks.json")
    assert sha(path) in (reference["new_before_refill"],reference["audit"]["board_hash"])
    original = path.read_text()
    layers = read(REF/"power-geometry.json")["layers"]
    old,new,_ = changeset()
    entries = Counter(tuple(r) for r in old)
    def edit(m):
        key = tuple(parse(m[0],layers))
        if entries[key]:
            entries[key]-=1
            return ""
        return m[0]
    text,num = SEGMENT.subn(edit,original)
    assert num==1015 and not +entries
    i = SEGMENT.search(text).start()
    text = text[:i]+"".join(block(t,layers) for t in new)+text[i:]
    assert SEGMENT.sub("",text)==SEGMENT.sub("",original)
    j = text.index("\n\t(zone\n")
    return text[:j]+"".join(area(name,coords) for name,coords in windows().items())+text[j:]

