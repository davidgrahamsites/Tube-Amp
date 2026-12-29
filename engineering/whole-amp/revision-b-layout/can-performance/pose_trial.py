"""Resolve the rotated diode's ground return and measure the first full-length 0.40 mm branch."""
from pathlib import Path
import sys,json,gc,resource
from capture_board import E,L,staging,stage,PCB,sha,read,OLD
sys.path.insert(0,str(L/"can-redundancy"))
import tilt
import branches_trial as branches
from ground_store import storage
from adapter import version,finish,load_board
from branches import solve
import plane
FOLDER=L/"can-redundancy"
BASIS=FOLDER/"evidence/rotated-native.json"
BASE=L/"clearance/evidence"
TARGET=E/"pose-return.json"
STUDY=E/"pose-feed.json"


def control():
    r=read(BASIS)
    assert r["drc_exit"]==0 and r["reference"]==staging.read(staging.HERE/"evidence/checks.json")["refilled_hash"]
    assert not any(r[k] for k in ("release","operation_authorized","hardware_verified"))
    assert all(sha(FOLDER/k)==v for k,v in r["source_hashes"].items())
    paths=[Path(__file__),BASIS,BASE/"power-plane.json",Path(plane.__file__),Path(__file__).with_name("ground_store.py"),
         L/"current/branches.py",L/"current/adapter.py",L/"current/dissipation.py"]
    return dict(pcb_hash=r["native"],source_hash=sha(OLD),code={str(p.relative_to(L)):sha(p) for p in paths},
        revision=version(),release=False,hardware_verified=False)


def run():
    initial=control()
    with stage() as (out,record,external):
        tilt.prepare(out)
        print("pose_trial.py","run native checks",flush=True)
        tilt.run(out)
        assert sha(out/PCB)==initial["pcb_hash"]
        b=load_board(out/PCB)
        altered=branches.h.digest(b)
        expect=read(BASIS)["hashes"]
        assert all(altered[k]==v for k,v in expect.items())
        source=read(BASE/"thermal-inputs.json")["copper"]["trial"]
        assert sorted(k for k in source if altered[k]!=source[k])==sorted(expect)
        assert len(b.tracks)==1034 and not b.warnings and not b.stackup.defaults_used
        thin=finish(b)
        prior=read(BASE/"branch-changes.json")["groups"]["B_RAW"]
        paths={}
        for pin in ("C30.1","R501.1","R546.1"):
            for cond,board,wall in (("nominal",b,20),("reduced",thin,15)):
                rec=solve(board,"B_RAW",["J1106.3"],[pin],prior["amp"],.075,wall)
                assert not rec["warnings"]
                paths[pin+"-"+cond]=rec
                print("pose_trial.py",pin,cond,rec["mohm"],flush=True)
        loss=dict(**initial,copper=altered,grid_mm=.075,amp=prior["amp"],budget_mohm=prior["budget_mohm"],
            results=paths,within_budget=all(q["mohm"]<prior["budget_mohm"] for q in paths.values()))
        STUDY.write_text(json.dumps(loss,indent=1,allow_nan=False)+"\n")
        del b
        gc.collect()
        with storage(staging.CACHE):
            result=plane.trial(thin,"power",.075)
        assert not result["warnings"] and result["residual"]<1.e-6
        assert abs(result["omitted_fraction"])<.0005
        assert control()==initial and sha(out/PCB)==initial["pcb_hash"]
    assert not out.exists()
    rec=dict(**initial,ground=altered["GND"],tag="power",solver_hash=sha(Path(plane.__file__)),group=result)
    TARGET.write_text(json.dumps(rec,separators=(",",":"),allow_nan=False)+"\n")
    print("pose_trial.py",result["mohm"],"mΩ",round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1048576),"MiB",flush=True)


def verify():
    meta=control()
    s,g=read(STUDY),read(TARGET)
    assert all(s[k]==g[k]==v for k,v in meta.items())
    assert len(s["results"])==6 and s["copper"]["GND"]==g["ground"]==read(BASIS)["hashes"]["GND"]
    assert s["within_budget"]==all(q["mohm"]<s["budget_mohm"] for q in s["results"].values())
    assert all(not q["warnings"] and q["residual"]<1.e-6 for q in list(s["results"].values())+[g["group"]])
    ref=read(BASE/"power-plane.json")["group"]
    r=g["group"]
    assert all(r[k]==ref[k] for k in ("source","sink","calculation_A","grid_mm","full_plane"))
    assert abs(r["watts"]-r["mohm"]*.001*r["calculation_A"]**2)<r["watts"]*1.e-6
    print("pose_trial.py",s["within_budget"],s["results"]["R546.1-reduced"]["mohm"],g["group"]["mohm"],flush=True)


if __name__=="__main__":
    assert __debug__
    if sys.argv[1:]==["--solve"]:run()
    else:assert sys.argv[1:]==["--check"]
    verify()
