"""Compare actual KiCad copper and the three front plots with the signed T05-B study."""
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
import json,re,sys
from shapely import Point,Polygon,union_all
import lands_c as c
import seal_b as b
from seal_b import audit,digest
from lands_c import read,D,B
PCB="T05_Return.kicad_pcb"
PLOTS=("F_Cu","F_Paste","F_Mask")


def number(x):
    return round(float(x),7)


def bounds(g):
    return list(map(number,g.bounds))


def plot_rects(path):
    """Ignore unrelated round pads and strokes. Require four distinct axis-aligned corners."""
    root=ET.parse(path).getroot()
    assert root.get("viewBox").startswith("0.0000 0.0000 297.")
    assert all(e.get("transform") in (None,"translate(0 0) scale(1 1)") for e in root.iter())
    data=Counter()
    for el in root.iter("{http://www.w3.org/2000/svg}path"):
        s=el.get("d","").strip()
        if not re.fullmatch(r"M[\s\d.,-]+Z",s) or 'stroke:none' not in el.get("style",""):
            continue
        xy=[tuple(map(float,p.split(","))) for p in s[1:-1].split()]
        if len(xy)!=4:continue
        rect=Polygon(xy)
        if rect.is_valid and rect.area>0 and rect.equals(rect.envelope):
            data[tuple(bounds(rect))]+=1
    return data


def foil(board):
    items=[]
    for p in board.pads():
        if "F.Cu" in p.layers and p.number:items.append((p.net,p.geom,p.ref+"."+p.number))
    items.extend((p.net,p.geom,"trace") for p in board.tracks if p.layer=="F.Cu")
    items.extend((p.net,p.geom,"via") for p in board.vias if "F.Cu" in p.layers)
    items.extend((z.net,z.fills["F.Cu"],z.name) for z in board.zones if "F.Cu" in z.fills)
    return items


def compare(board,before):
    assert not board.warnings and not board.stackup.defaults_used
    assert [q.thickness_mm for q in board.stackup.copper]==[.070,.018,.018,.070]
    assert (len(board.footprints),len(board.tracks),len(board.vias),len(board.zones))==(61,204,63,3)
    assert audit.exposed(board)==read(D/"evidence/native.json")["pad33"]
    for key,props in [("footprints","ref value x y angle side"),("tracks","start end width layer net"),
                      ("vias","x y diameter drill net via_type layers")]:
        index=lambda obj:Counter(tuple(str(getattr(q,k)) for k in props.split()) for q in getattr(obj,key))
        assert index(board)==index(before),key
    for z in board.zones:
        old=next(x for x in before.zones if x.name==z.name)
        assert z.net==old.net and z.outline.equals(old.outline) and z.fills.keys()==old.fills.keys()
        assert all(g.equals(old.fills[k]) for k,g in z.fills.items())
    pads=lambda obj:{(p.ref,p.number):p for p in obj.pads() if p.number}
    orig,new=pads(before),pads(board)
    assert orig.keys()==new.keys() and len(new)==145 and len({p.net for p in new.values()})==31
    assert {(k,p.net) for k,p in orig.items()}=={(k,p.net) for k,p in new.items()}
    assert {p.ref for k,p in new.items() if not orig[k].geom.equals(p.geom)}==set(c.REFERENCES)
    metal=union_all([p.geom for p in new.values()]+[q.geom for q in board.tracks+board.vias]+
                    [q for z in board.zones for q in z.fills.values()])
    clear=[number(Point(p.x,p.y).distance(metal)) for p in board.pads() if p.kind=="np_thru_hole"]
    assert len(clear)==4 and min(clear)>=4.35
    front=foil(board)
    holes=[(Point(p.x,p.y),p.drill/2) for p in list(board.pads())+board.vias if p.drill]
    rows={}
    for ref in c.REFERENCES:
        fp=next(p for p in board.footprints if p.ref==ref)
        assert len(fp.pads)==2
        assert number(fp.pads[0].geom.distance(fp.pads[1].geom))==1.0
        x,y,u,v=union_all([p.geom for p in fp.pads]).bounds
        assert sorted(map(number,(u-x,v-y)))==[1.2,3.]
        for p in fp.pads:
            n=ref+"."+p.number
            q=orig[ref,p.number]
            assert p.shape=="rect" and p.size==(1.,1.2) and p.layers==["F.Cu"] and p.kind=="smd"
            assert q.size==(.80,.95) and q.shape=="roundrect"
            at=Point(q.x,q.y)
            assert number(p.geom.centroid.distance(at))==.175 and number(p.geom.boundary.distance(at))==.325
            runs=[t.geom for t in board.tracks if t.layer=="F.Cu" and t.net==p.net and t.geom.intersects(p.geom)]
            contact=union_all(runs).intersection(p.geom).area
            assert contact>.02,n
            gap,net,what=min((g.distance(p.geom),net,what) for net,g,what in front if net!=p.net)
            drill=min(h.distance(p.geom)-r for h,r in holes)
            assert gap>=.2-1e-6 and drill>=.245-1e-6
            rows[n]=dict(net=p.net.split("/")[-1],prior_bounds_mm=bounds(q.geom),bounds_mm=bounds(p.geom),
                prior_area_mm2=number(q.geom.area),area_mm2=number(p.geom.area),overlap_mm2=number(contact),
                nearest=what,neighbor=net.split("/")[-1],gap_mm=number(gap),hole_gap_mm=number(drill))
    return dict(mount_radius_mm=clear,lands=rows,identical_other_pins=len(new)-len(rows),
                front_copper_change_mm2=number(union_all([g for _,g,_ in front]).area-
                                              union_all([g for _,g,_ in foil(before)]).area))


def measure(home,proof,plots):
    d=read(proof/"drc.json")
    assert set(d["included_severities"])=={"error","warning","exclusion"}
    assert all(d[k]==[] for k in ["violations","unconnected_items","ignored_checks","schematic_parity"])
    assert d["source"]==PCB and d["kicad_version"]=="10.0.6"
    erc=read(proof/"erc.json")
    assert len(erc["sheets"])==5 and all(not z["violations"] for z in erc["sheets"])
    expected=c.base.native_map(c.target())
    ident=read(proof/"identity.json")
    assert ident["components"]==expected==read(proof/"intent.json")
    assert ident["revision"]=="T05-C" and len(ident["checks"])==9
    assert all(digest(home/p)==v for p,v in ident["schematic_hashes"].items())
    rules=read(home/"T05_Return.kicad_pro")
    assert not rules["erc"]["erc_exclusions"] and "ignore" not in rules["erc"]["rule_severities"].values()
    assert not rules["board"]["design_settings"]["drc_exclusions"]
    board=audit.adapter.load_board(home/PCB)
    assert {q.ref:q.value for q in board.footprints}=={k:r["value"] for k,r in expected.items()}
    assert (home/PCB).read_text().count('"T05_Study:'+c.LAND+'"')==4
    info=compare(board,audit.adapter.load_board(B/"board"/PCB))
    windows={}
    for layer in PLOTS:
        shapes=plot_rects(plots/("T05_Return-"+layer+".svg"))
        windows[layer]={name:shapes[tuple(row["bounds_mm"])] for name,row in info["lands"].items()}
        assert list(windows[layer].values())==[1]*8,windows
    return dict(**info,apertures=windows,board_sha256=digest(home/PCB),drc_sha256=digest(proof/"drc.json"),
        parent_sha256=digest(B/"board"/PCB),references=61,pins=145,nets=31,required_links=114,
        tracks=204,vias=63,zones=3,release=False,hardware_verified=False)


if __name__=="__main__":
    assert __debug__
    b.validate()
    h=Path(sys.argv[1]).resolve()
    assert D.parents[2] not in h.parents and h.name=="carrier-c"
    report=measure(h,h,h/"foil")
    if "--check" in sys.argv:assert report==read(h/"geometry.json")
    else:(h/"geometry.json").write_text(json.dumps(report,indent=1)+"\n")
    print("inspect_c.py",len(report["lands"]),"pads, 24 plot checks. Net front copper change",
        report["front_copper_change_mm2"],"mm². Minimum foreign copper gap",min(r["gap_mm"] for r in report["lands"].values()))
