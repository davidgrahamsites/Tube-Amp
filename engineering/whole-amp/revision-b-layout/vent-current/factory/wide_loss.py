"""Regenerate seven changed wide networks and retain only identical earlier bases."""
import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import numpy as np
from wide_sources import (BASE,CACHE,CENTER,CHANGED,FIRST,GEO,HERE,OUT,RECORD,SMALL,TARGET,
    candidate,digest,finish,load_trial,pinned,read,sha,version,write)
from vent_loss import LOCAL,MAPPED,RAW
from vent_ports import PHYSICAL,validate
from foil import analyze,runs
from branches import solve
from ports import CIRCUITS,response

NET = "COIL_CH"
LABELS = {**PHYSICAL,
    NET:"J1005.2 K1.16 K2.16 D331.2 D332.2",
    "DR_BASS_BOTTOM":"C17.2 J1016.3 J1017.1",
    "DR_BASS_TOP":"C16.2 J1015.3 J1016.1 J1016.2",
    "DR_TONE":"R23.2 C16.1 C17.1",
    "DR_TREBLE_TOP":"C15.2 J1015.1"}


def inputs():
    files = [RECORD,*[HERE/(n+".py") for n in ("wide_sources","wide_geometry","wide_loss",
                                          "vent_sources","vent_geometry","vent_ports","vent_loss")]]
    return {f.name:sha(f) for f in files}


def branch(board,fine,base):
    paths = []
    assert min(t.width for t in fine.tracks if t.net==NET)>=3*base["cell_mm"]
    for path in base["paths"]:
        row = dict(source=path["source"],sink=path["sink"])
        for label,pcb,wall in (("nominal",board,20),("reduced",fine,15)):
            trial = solve(pcb,NET,[row["source"]],[row["sink"]],base["amp"],base["cell_mm"],wall)
            assert not trial["warnings"] and trial["residual"]<1.e-6
            row[label] = trial
        print("wide_loss.py  /  branch",row["sink"],round(row["reduced"]["mohm"],5),"mΩ",flush=True)
        paths.append(row)
    peak = max(row["reduced"]["mohm"] for row in paths)
    return dict(base,paths=paths,worst_mohm=peak,within_copper_budget=peak<base["budget_mohm"])


def foil_rows(thin,prior,changed):
    before = {q[0]:q for q in runs("main",read(CENTER/"main-geometry.json"),prior,.2)}
    now = {q[0]:q for q in runs("main",read(GEO),dict(prior,COIL_CH=changed),.2)}
    assert len(before)==88 and set(now)==set(before)
    assert all(before[k]==now[k] for k in now if k!=NET)
    assert all(before[k][1:3]==now[k][1:3] for k in now)
    rows = {}
    for net in SMALL:
        job = now[net]
        assert min(t.width for t in thin.tracks if t.net==net)>=3*job[5]
        rows[net] = analyze("main",thin,job)
        print("wide_loss.py  /  probe",net,job[1:3],round(rows[net]["mohm"],5),"mΩ",flush=True)
    return rows


def bases(thin,h,folder):
    assert set(LABELS)==set(CHANGED)-{"GND"}
    prior = read(CENTER/"physical-ports.json")
    groups = prior["groups"]
    with np.load(CENTER/RAW,allow_pickle=False) as old:
        tables = {k:old[k] for k in old.files if k not in SMALL}
    for net,text in LABELS.items():
        names = text.split()
        assert set(names)=={p.id for p in thin.pads() if p.net==net}
        if net in SMALL:
            print("wide_loss.py  /  ports",net,len(names),flush=True)
            groups[net],tables[net] = response(thin,net,names,h if net==NET else .075)
        validate(groups[net],tables[net])
    # The heat assignment has two coil loads. Suppressor diode terminals are optional probes.
    labels = CIRCUITS["main"][NET].split()
    assert labels==LABELS[NET].split()[:3]
    primary,table = response(thin,NET,labels,h)
    validate(primary,table)
    np.savez_compressed(folder/RAW,**tables)
    np.savez_compressed(folder/MAPPED,COIL_CH=table)
    return groups,primary


def run(path,folder):
    stamp = inputs()
    pcb = load_trial(path)
    state = read(RECORD)
    assert digest(pcb)==state["copper"]["trial"] and state["inputs"]==pinned()
    thin = finish(pcb)
    prior = read(CENTER/"main-branches.json")["groups"]
    changed = branch(pcb,thin,prior[NET])
    foil = foil_rows(thin,prior,changed)
    groups,primary = bases(thin,changed["cell_mm"],folder)
    data = dict(pcb_hash=TARGET,source_hash=BASE,prior_hash=FIRST,revision=version(),inputs=stamp,
        branch=changed,foil=foil,physical=groups,heat_COIL_CH=primary,
        physical_file_hash=sha(folder/RAW),heat_file_hash=sha(folder/MAPPED),
        notes=["COIL_CH uses K1.16 and K2.16 for the two heat inputs.",
               "The full physical basis includes D331.2 and D332.2 for a separate suppressor study.",
               "Keep the B_PRE aggregate inputs. Physical alternatives replace assigned paths.",
               "Recompute the wider ground independently."],release=False,hardware_verified=False)
    assert inputs()==stamp and pinned()==state["inputs"]
    write(folder/LOCAL,data)


def verify(folder=OUT):
    data = read(folder/LOCAL)
    assert data["inputs"]==inputs() and data["pcb_hash"]==TARGET and data["prior_hash"]==FIRST
    assert data["physical_file_hash"]==sha(folder/RAW) and data["heat_file_hash"]==sha(folder/MAPPED)
    assert data["branch"]["within_copper_budget"] and len(data["branch"]["paths"])==2
    assert set(data["foil"])==set(SMALL)
    for row in data["foil"].values():
        total = sum(t[-1] for t in row["tile_W"]+row["hole_W_by_layer"])
        assert row["residual"]<1.e-6 and not row["warnings"]
        assert abs(total-row["watts"])<max(1.e-12,1.e-6*row["watts"])
    old = read(CENTER/"physical-ports.json")["groups"]
    with np.load(folder/RAW,allow_pickle=False) as raw,np.load(folder/MAPPED,allow_pickle=False) as heat, \
         np.load(CENTER/RAW,allow_pickle=False) as previous:
        assert set(raw.files)==set(LABELS)==set(data["physical"]) and heat.files==[NET]
        for name,group in data["physical"].items():
            assert [group["anchor"],*group["sinks"]]==LABELS[name].split()
            validate(group,raw[name])
            if name not in SMALL:
                assert group==old[name] and np.array_equal(previous[name],raw[name])
        assignment = data["heat_COIL_CH"]
        assert [assignment["anchor"],*assignment["sinks"]]==CIRCUITS["main"][NET].split()
        validate(assignment,heat[NET])
    return data


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate",type=Path)
    parser.add_argument("--record",action="store_true")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    if not args.check:
        with TemporaryDirectory(dir=CACHE,prefix="MainWideSmall-") as tmp:
            folder = Path(tmp)
            with candidate(args.candidate) as path:
                run(path,folder)
            verify(folder)
            for name in (LOCAL,RAW,MAPPED):
                if args.record and not (OUT/name).exists():
                    shutil.copyfile(folder/name,OUT/name)
                assert sha(OUT/name)==sha(folder/name)
    print("wide_loss.py  /  seven net checks passed",verify()["branch"]["worst_mohm"])
