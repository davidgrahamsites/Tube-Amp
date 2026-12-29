"""Solve only B_RAW and B_SCREEN on the verified routing trial. Retain the signed tile responses."""
from pathlib import Path
import json,sys
import numpy as np
from capture_board import board,check,L,E,read,sha,OLD,META
sys.path.insert(0,str(L/"clearance/factory"))
import hv_losses as h
BASE=L/"clearance/evidence"
OUT=E/"branches.json"
TABLE=E/"changed-ports.npz"
CHANGED=("B_RAW","B_SCREEN")
NETS=sorted((*CHANGED,"GND"))


def basis():
    doc=read(BASE/"thermal-inputs.json")
    stamp=check()
    assert h.version()==doc["revision"] and sha(OLD)==doc["pcb_hash"]==stamp["source"]
    assert all(sha(BASE/k)==v for k,v in doc["products"].items())
    files=[Path(__file__),META,BASE/"thermal-inputs.json",L/"spread/factory/spread_transfer.py",
           L/"mating/factory/mesh.py",*[L/"current"/(s+".py") for s in ["adapter","branches","ports","dissipation","foil"]]]
    return dict(pcb_hash=stamp["trial"],source_hash=sha(OLD),revision=doc["revision"],
            inputs={str(p.relative_to(L)):sha(p) for p in files},release=False,hardware_verified=False)


def model(path):
    b=h.load_board(path)
    assert not b.stackup.defaults_used and not b.warnings and len(b.tracks)==1021
    assert [p.thickness_mm for p in b.stackup.copper]==[.07]+[.035]*6+[.07]
    current=h.digest(b)
    previous=read(BASE/"thermal-inputs.json")["copper"]["trial"]
    assert current.keys()==previous.keys() and len(current)==115
    assert sorted(k for k in current if previous[k]!=current[k])==NETS
    return b,current


def calc():
    keys=basis()
    with board() as p:
        assert sha(p)==keys["pcb_hash"]
        actual,current=model(p)
        reduced=h.finish(actual)
        previous=read(BASE/"branch-changes.json")["groups"]
        foil=read(BASE/"power-foil.json")
        ports=read(BASE/"power-ports.json")
        paths,maps={},{}
        for net in CHANGED:
            paths[net]=h.update(actual,reduced,net,previous[net])
            maps[net]=h.foil_row(reduced,net,foil,paths[net])
        tiles=h.changed_ports(reduced,ports,CHANGED)
        assert basis()==keys
        np.savez_compressed(TABLE,**tiles)
        rec=dict(**keys,groups=paths,foil=maps,copper=current,ports={net:ports["groups"][net] for net in CHANGED},
                 table=sha(TABLE))
        OUT.write_text(json.dumps(rec,separators=(",",":"),allow_nan=False)+"\n")


def verify():
    stamp=basis()
    doc=read(OUT)
    assert doc["table"]==sha(TABLE) and all(doc[k]==v for k,v in stamp.items())
    prior=read(BASE/"branch-changes.json")["groups"]
    assert list(doc["groups"])==list(CHANGED)
    n=0
    with np.load(TABLE,allow_pickle=False) as tiles:
        for net,row in doc["groups"].items():
            a=doc["ports"][net]
            r=np.array(a["terminal_ohm"])
            assert np.min(np.linalg.eigvalsh(r))>0 and max(abs(r-r.T).ravel())<1.e-7
            total=tiles[net][:,4:].sum(axis=0)
            np.testing.assert_allclose(total,[r[i,j] if i==j else r[i,j]+r[j,i] for i,j in a["elements"]],atol=1.e-8,rtol=5.e-5)
            assert row["within_copper_budget"]==(row["worst_mohm"]<row["budget_mohm"])
            for item,base in zip(row["paths"],prior[net]["paths"],strict=True):
                assert item["source"]==base["source"] and item["sink"]==base["sink"]
                for k in ("nominal","reduced"):
                    trial=item[k]
                    assert not trial["warnings"] and trial["residual"]<1.e-6
                    assert abs(trial["mW"]-row["amp"]**2*trial["mohm"])<1.e-8
                    assert abs(trial["integral_mW"]-trial["mW"])<max(1.e-6,trial["mW"]*1e-5)
                    n+=1
            print("branches_trial.py",net,prior[net]["worst_mohm"],row["worst_mohm"],row["budget_mohm"],flush=True)
    assert n==30
    print("branches_trial.py",n,"paths, 115 net identities, two multiport maps",flush=True)


if __name__=="__main__":
    assert __debug__
    if sys.argv[1:]==["--solve"]:calc()
    else:assert sys.argv[1:]==["--check"]
    verify()
