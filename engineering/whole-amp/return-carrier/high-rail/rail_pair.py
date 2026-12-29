"""Match R10 and R13, contact resistance, air, copper and drive across the B and C boards."""
from pathlib import Path
from contextlib import nullcontext
import sys,json,gc
import numpy as np
import solve_rail as t
from solve_rail import rd,sha,read,E,D
sys.path.insert(0,str(D/"revision-c/analysis"))
import thermal_c as tc

STUDY=("reference","fixed","increased")
SELECTION=("B","equal")
CONTACT=("stress","ideal")


def selected():
    for key in STUDY:
        for control in SELECTION:
            for contact in CONTACT:
                if key=="reference" and contact=="ideal":continue
                yield f"{key}-{control}-C20-{contact}",key,control,contact


def paths(letter):
    y=D/("revision-"+letter)/"analysis"
    src=[Path(__file__),Path(t.__file__),Path(t.mat.__file__),Path(t.plate.__file__),Path(t.native.__file__),
          *map(Path,rd.CODE),y/"evidence/board-loads.json",y/"evidence/material-thin.json",y.parent/"evidence/seal.json"]
    if letter=="c":src.extend([Path(tc.__file__),Path(tc.m.__file__)])
    for drive in STUDY:
        if drive=="reference":continue
        src.extend([rd.direct_path("bound-low",424,drive),rd.HERE/f"command-bound-low-{drive}.json"])
    return {str(p.relative_to(D.parent)):sha(p) for p in src}


def project(work,letter,drives):
    reader=rd.wires.open_reader(work,True)
    archive=read(rd.model.OUT)
    assert reader.files.items()<=archive["electrical"].items()
    assert archive["inputs"]==rd.model.sources()
    loaded=[]
    for name,key,control,contact in selected():
        row=rd.allocate(reader,drives[key],"C20",True,control,contact=="ideal")
        z=row.tiles(reader)
        info=row.detail
        assert abs(z[:,4].sum()-info["copper_W"])<1.e-9
        assert abs(sum(info["parts_W"].values())+info["copper_W"]-info["total_board_W"])<1e-9
        if key=="reference":
            known=archive["results"][f"thin-bound-low-424-C20-stress-{control}"]
            assert abs(info["total_board_W"]-known["total_board_W"])<1e-10
        loaded.append((name,info,z[z[:,4]>0]))
    return loaded


def run(root,letter,check):
    assert letter in ("b","c")
    drives={key:rd.drive_case(root,"bound-low",424,key)for key in STUDY}
    work=tc.m.Cache(root) if letter=="c" else root
    p=E/f"matched-{letter}.json"
    inputs=paths(letter)
    with tc.adapted() if letter=="c" else nullcontext():
        parts=project(work,letter,drives)
        gc.collect()
        specs=("fixed","bound-low",424,"thin","restricted",.125)
        identity=sha(t.native.BOARD)
        assert identity==read(D/("revision-"+letter)/"evidence/seal.json")["files"][t.native.BOARD.name]
        if not check:
            rows=t.calculate(work,specs,parts)
            assert paths(letter)==inputs
            rec=dict(board=identity,inputs=inputs,step_mm=.125,air="restricted",foil="thin",
                endpoint="bound-low",carrier_kHz=424,results=rows,release=False,hardware_verified=False)
            p.write_text(json.dumps(rec,separators=(",",":"),allow_nan=False)+"\n")
        doc=read(p)
        assert doc["inputs"]==inputs and doc["board"]==identity and not doc["release"] and not doc["hardware_verified"]
        rows=doc["results"]
        assert len(rows)==10
        for name,info,tiles in parts:
            r=rows[name]
            assert abs(sum(r["faces_W"].values())-info["total_board_W"])<1.e-7
            assert abs(r["total_W"]-info["total_board_W"])<1.e-9
            assert abs(r["copper_W"]-tiles[:,4].sum())<1.e-9
            key,short=name.split("-",1)
            if key=="reference":
                ref=read(t.native.E/"tray-thin-0.125-restricted.json")["results"]
                orig=ref["thin-bound-low-424-C20-stress-"+short.split("-")[0]]
            elif letter=="b" and short.endswith("ideal"):
                orig=read(t.file(key,*specs[1:]))["results"][short]
            else:orig=None
            if orig:
                assert abs(r["max_C"]-orig["max_C"])<.0001
                for ref in t.PROBES:
                    assert abs(r["terminals"][ref]["peak_C"]-orig["terminals"][ref]["peak_C"])<.0001
            print("rail_pair.py",letter,name,round(r["max_C"],6),round(r["total_W"],9),flush=True)


if __name__=="__main__":
    assert __debug__
    for stage in sys.argv[2:]:
        if stage=="--check":continue
        run(Path(sys.argv[1]),stage,"--check" in sys.argv)
        gc.collect()
