"""Check every wide-relief net against the centered Main board and the control."""
import argparse
from collections import Counter
from pathlib import Path
from wide_sources import (AUDIT,BASE,CENTER,CHANGED,CHECK,DELTA,FIRST,GEO,OUT,RECORD,TARGET,
                          candidate,digest,load_trial,materialize,pinned,read,version,write)
from vent_geometry import audit_holes


def pins(geo):
    return Counter((k+"."+q[0],q[1]) for k,v in geo["parts"].items() for q in v["pads"] if q[1])


def audit(path):
    before = pinned()
    pcb = load_trial(path)
    actual = digest(pcb)
    parent = read(CENTER/"copper.json")
    orig,via = (parent["copper"][k] for k in ("reference","trial"))
    assert len(actual)==88 and set(actual)==set(orig)==set(via)
    assert sorted(n for n in via if via[n]!=actual[n])==list(DELTA)
    assert sorted(n for n in orig if orig[n]!=actual[n])==list(CHANGED)
    x,y = read(CENTER/"main-geometry.json"),read(GEO)
    assert all(x[k]==y[k] for k in ("outline","layers","edge_circles"))
    assert len(x["parts"])==len(y["parts"])==140
    moved = sorted(k for k,v in x["parts"].items() if y["parts"][k]!=v)
    assert moved==read(AUDIT)["moved_since_vent"]==sorted(read(CHECK)["moves"])
    assert pins(x)==pins(y)==Counter((p.id,p.net) for p in pcb.pads()
                              if p.net and not p.net.startswith("unconnected-("))
    vents = audit_holes(pcb,y)
    assert min(q["gap_mm"] for h in vents for q in h["nearest"].values())>1.60
    assert pinned()==before
    return dict(pcb_hash=TARGET,source_hash=BASE,prior_hash=FIRST,revision=version(),inputs=before,
        copper=dict(reference=orig,trial=actual,changed=list(CHANGED)),centered=dict(trial=via,changed=list(DELTA)),
        moved_since_vent=moved,extra_terminals=parent["extra_terminals"],vents=vents,source_count=parent["source_count"],
        target_count=len(pcb.pads()),cases=dict(total=88,changed=13,reused_B1=75,reused_centered=80),
        release=False,hardware_verified=False)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate",type=Path)
    parser.add_argument("--record",action="store_true")
    args = parser.parse_args()
    with candidate(args.candidate) as path:
        data = audit(path)
    if args.record:
        materialize()
        if not RECORD.exists():
            write(RECORD,data)
    assert read(RECORD)==data
    print("wide_geometry.py  /  changed since centered",data["centered"]["changed"])
    print("Minimum vent edge gaps in mm",[min(q["gap_mm"] for q in h["nearest"].values()) for h in data["vents"]])
