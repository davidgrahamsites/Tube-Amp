"""Resolve both changed high-voltage branches on the independent can discharge trial."""
from pathlib import Path
import sys,json
import numpy as np
from capture_board import E,OLD,L,sha,read
import discharge_board as study
import branches_trial as base
from branches_trial import h,BASE,CHANGED,NETS
from branches import solve
NATIVE=study.FOLDER/"evidence/wide-032.json"
LOG=E/"wide-branches.json"
TILES=E/"wide-ports.npz"


def control():
    k=read(NATIVE)
    job=study.check()
    assert k["native"]==job["trial"] and k["prefill"]==job["before_fill"] and k["source"]==sha(OLD)
    assert k["drc_exit"]==0 and not any(k[p] for p in ("hardware_verified","operation_authorized","release"))
    assert all(sha(study.FOLDER/name)==v for name,v in k["sources"].items())
    asserts=k["tallies"]["trace"]
    assert asserts["both_keep_a_path"]==asserts["cases"]==47
    assert base.basis()["revision"]==h.version()
    return dict(pcb_hash=k["native"],parent=sha(OLD),revision=h.version(),inputs={
        str(p.relative_to(L)):sha(p) for p in [Path(__file__),study.NATIVE,NATIVE,
        BASE/"thermal-inputs.json",L/"current/foil.py",L/"current/ports.py",L/"current/branches.py",
        L/"current/dissipation.py",L/"current/adapter.py",L/"mating/factory/mesh.py",L/"spread/factory/spread_transfer.py"]},
        release=False,operation_authorized=False,hardware_verified=False)


def characterize(model,name,grid):
    row=read(BASE/"branch-changes.json")["groups"][name]
    assert min(t.width for t in model.tracks if t.net==name)>=3*grid
    return dict(row,cell_mm=grid)


def solve_all():
    guard=control()
    receipt=read(NATIVE)
    with study.board() as p:
        board=h.load_board(p)
        assert len(board.tracks)==1037 and not board.warnings and not board.stackup.defaults_used
        cu=h.digest(board)
        former=read(BASE/"thermal-inputs.json")["copper"]["trial"]
        assert cu.keys()==former.keys() and len(cu)==115
        assert sorted(k for k in cu if cu[k]!=former[k])==NETS
        assert all(cu[k]==v for k,v in receipt["net_hashes"].items())
        red=h.finish(board)
        ports=read(BASE/"power-ports.json")
        foil=read(BASE/"power-foil.json")
        raw,maps={},{}
        for key in CHANGED:
            group=characterize(red,key,.075)
            raw[key]=h.update(board,red,key,group)
            foil["groups"][key]["grid_mm"]=.075
            ports["groups"][key]["grid_mm"]=.075
            maps[key]=h.foil_row(red,key,foil,raw[key])
        tables=h.changed_ports(red,ports,CHANGED)
        np.savez_compressed(TILES,**tables)
        extra={}
        for label,part in (("B_RAW","R546.1"),("B_SCREEN","D510.2")):
            for um in (60,75):
                extra[f"{label}-{um}"]=solve(red,label,["J1106.3" if label=="B_RAW" else "J1106.5"],
                    [part],raw[label]["amp"],um*.001,15)
        assert guard==control()
        data=dict(**guard,copper=cu,groups=raw,foil=maps,extra=extra,
            ports={k:ports["groups"][k]for k in CHANGED},table=sha(TILES))
        LOG.write_text(json.dumps(data,separators=(",",":"),allow_nan=False)+"\n")


def verify():
    doc=read(LOG)
    assert doc["table"]==sha(TILES) and all(doc[k]==v for k,v in control().items())
    with np.load(TILES,allow_pickle=False) as tables:
        n=0
        for net,group in doc["groups"].items():
            assert group["cell_mm"]==.075 and group["within_copper_budget"]==(group["worst_mohm"]<group["budget_mohm"])
            for p in group["paths"]:
                for mode in ("nominal","reduced"):
                    q=p[mode]
                    assert not q["warnings"] and q["residual"]<1.e-6
                    assert abs(q["mW"]-group["amp"]**2*q["mohm"])<1.e-9
                    assert abs(q["integral_mW"]-q["mW"])<max(1.e-6,q["mW"]*1.e-5)
                    n+=1
            record=doc["ports"][net]
            r=np.asarray(record["terminal_ohm"])
            assert np.linalg.eigvalsh(r).min()>0 and np.abs(r-r.T).max()<1e-7
            np.testing.assert_allclose(tables[net][:,4:].sum(axis=0),[r[i,j] if i==j else r[i,j]+r[j,i]
                for i,j in record["elements"]],atol=1.e-8,rtol=5.e-5)
            assert all(not doc["extra"][f"{net}-{h}"]["warnings"] for h in (60,75))
            print("wide_copper.py",net,"max",group["worst_mohm"],group["within_copper_budget"],
                  [doc["extra"][f"{net}-{h}"]["mohm"] for h in (60,75)],flush=True)
        assert n==30
    return doc


if __name__=="__main__":
    assert __debug__
    if sys.argv[1:]==["--solve"]:solve_all()
    else:assert sys.argv[1:]==["--check"]
    verify()
