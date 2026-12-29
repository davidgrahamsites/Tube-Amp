"""Match D against C for copper changes. Compare all ten PTFR pads to their original B lands."""
from pathlib import Path
import sys,json
from unittest.mock import patch
import lands_d as c
from lands_d import read,D,C
import seal_c as b
import inspect_c as scan
from inspect_c import audit,digest,PCB,PLOTS,plot_rects


def compare(board,before):
    with patch.object(scan.c,"REFERENCES",("R5",)):
        changed=scan.compare(board,before)
    assert len(changed["lands"])==2 and changed["identical_other_pins"]==143
    basis=audit.adapter.load_board(c.parent.B/"board"/PCB)
    with patch.object(scan.c,"REFERENCES",c.REFERENCES):
        all_five=scan.compare(board,basis)
    assert len(all_five["lands"])==10
    assert all(all_five["lands"][r]==v for r,v in changed["lands"].items())
    return dict(delta_from_C=changed,lands=all_five["lands"],mount_radius_mm=changed["mount_radius_mm"],
                front_copper_change_mm2=changed["front_copper_change_mm2"])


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
    assert ident["revision"]=="T05-D" and len(ident["checks"])==9
    assert all(digest(home/p)==v for p,v in ident["schematic_hashes"].items())
    rules=read(home/"T05_Return.kicad_pro")
    assert not rules["erc"]["erc_exclusions"] and "ignore" not in rules["erc"]["rule_severities"].values()
    assert not rules["board"]["design_settings"]["drc_exclusions"]
    board=audit.adapter.load_board(home/PCB)
    assert {q.ref:q.value for q in board.footprints}=={k:r["value"] for k,r in expected.items()}
    assert (home/PCB).read_text().count('"T05_Study:'+c.LAND+'"')==5
    info=compare(board,audit.adapter.load_board(C/"board"/PCB))
    windows={}
    for layer in PLOTS:
        shapes=plot_rects(plots/("T05_Return-"+layer+".svg"))
        windows[layer]={name:shapes[tuple(row["bounds_mm"])] for name,row in info["lands"].items()}
        assert list(windows[layer].values())==[1]*10,windows
    return dict(**info,apertures=windows,board_sha256=digest(home/PCB),drc_sha256=digest(proof/"drc.json"),
        parent_sha256=digest(C/"board"/PCB),references=61,pins=145,nets=31,required_links=114,
        tracks=204,vias=63,zones=3,release=False,hardware_verified=False)


if __name__=="__main__":
    assert __debug__
    b.validate()
    h=Path(sys.argv[1]).resolve()
    assert D.parents[2] not in h.parents and h.name=="carrier-d"
    report=measure(h,h,h/"foil")
    if "--check" in sys.argv:assert report==read(h/"geometry.json")
    else:(h/"geometry.json").write_text(json.dumps(report,indent=1)+"\n")
    print("inspect_d.py",len(report["lands"]),"pads, 30 plot checks. Net front copper change",
        report["front_copper_change_mm2"],"mm². Minimum foreign copper gap",min(r["gap_mm"] for r in report["lands"].values()))
