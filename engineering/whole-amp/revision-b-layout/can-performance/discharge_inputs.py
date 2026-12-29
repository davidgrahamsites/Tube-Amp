"""Join only identical net geometry and replace all changed losses for the Power trial."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import shutil,sys,json
import numpy as np
import discharge_mesh as grid
import discharge_board as study
from capture_board import L,E,read,sha,OLD,staging
import review_heat as heat

stack=heat.stack
BASE=L/"clearance/evidence"
PAIR={"B_RAW","B_SCREEN"}
KEY="wide"


def sources():
    return [Path(__file__),Path(grid.__file__),Path(study.__file__),study.NATIVE,grid.RECORD,
        BASE/"thermal-inputs.json",*[E/name for name in ("wide-branches.json","wide-ports.npz",
        "pose-return.json","pose-feed.json","power-geometry.json","power-audit.json")]]


def proof():
    signed=study.check()
    ref=read(BASE/"thermal-inputs.json")
    assert not ref["release"] and not ref["hardware_verified"]
    assert all(sha(BASE/k)==v for k,v in ref["products"].items())
    assert sha(OLD)==ref["pcb_hash"]==signed["source"]
    net=read(E/"wide-branches.json")
    assert net["table"]==sha(E/"wide-ports.npz") and net["pcb_hash"]==signed["trial"] and net["parent"]==ref["pcb_hash"]
    assert set(net["groups"])==set(net["foil"])==set(net["ports"])==PAIR
    before,after=ref["copper"]["trial"],net["copper"]
    assert after.keys()==before.keys() and len(before)==115
    assert {k for k in after if before[k]!=after[k]}==PAIR|{"GND"}
    assert all(sha(L/k)==v for k,v in net["inputs"].items())
    pose=read(E/"pose-feed.json")
    assert all(sha(L/k)==v for k,v in pose["code"].items())
    assert pose["source_hash"]==ref["pcb_hash"]
    ground=read(E/"pose-return.json")
    assert ground["code"]==pose["code"] and pose["pcb_hash"]==ground["pcb_hash"]
    assert after["GND"]==ground["ground"]==pose["copper"]["GND"]
    assert ref["revision"]==net["revision"]==ground["revision"]==grid.mesh.version()
    assert not any(d["release"] or d["hardware_verified"] for d in [net,pose,ground])
    result=ground["group"]
    prior=read(BASE/"power-plane.json")["group"]
    assert all(result[k]==prior[k] for k in ("source","sink","grid_mm","calculation_A","full_plane"))
    assert not result["warnings"] and result["residual"]<1.e-6 and result["grid_mm"]==.075
    return ref,net,ground


def combine(where):
    ref,net,ground=proof()
    before,after=ref["pcb_hash"],net["pcb_hash"]
    def update(kind,key="pcb_hash"):
        rec=read(BASE/("power-"+kind+".json"))
        assert rec[key]==before and rec["revision"]==ref["revision"]
        rec["unchanged_rows_from"]=before
        rec[key]=after
        return rec
    foil=update("foil")
    ports=update("ports")
    enable=update("enable","geometry_hash")
    assert ports["basis_file_hash"]==sha(BASE/"power-ports.npz")
    assert len(ports["groups"])==18 and len(foil["groups"])==119
    assert len(ref["copper"]["trial"])==foil["nets"]
    for key in PAIR:
        assert net["ports"][key]["sinks"]==ports["groups"][key]["sinks"]
        assert net["ports"][key]["anchor"]==ports["groups"][key]["anchor"]
        foil["groups"][key]=net["foil"][key]
        ports["groups"][key]=net["ports"][key]
    foil["groups"]["GND"]={k:v for k,v in ground["group"].items() if k not in ("tile_W","hole_W_by_layer")}
    foil["groups"]["GND"]["tiles_from"]="power-plane.json"
    plane=dict(ground,solved_on=ground["pcb_hash"],pcb_hash=after,matched_net="GND")
    with np.load(BASE/"power-ports.npz",allow_pickle=False)as old,np.load(E/"wide-ports.npz",allow_pickle=False)as fresh:
        assert set(fresh.files)==PAIR and set(old.files)==set(ports["groups"])
        table={k:fresh[k] if k in PAIR else old[k] for k in old.files}
        np.savez_compressed(where/"power-ports.npz",**table)
    ports["basis_file_hash"]=sha(where/"power-ports.npz")
    shutil.copyfile(BASE/"power-enable.npz",where/"power-enable.npz")
    assert enable["basis_hash"]==sha(where/"power-enable.npz")
    for k,doc in [("foil",foil),("ports",ports),("plane",plane),("enable",enable)]:
        (where/f"power-{k}.json").write_text(json.dumps(doc,allow_nan=False,separators=(",",":")))
    return {p.name:sha(p) for p in where.iterdir()}


class Stage:
    def __init__(self,folder,p):self.folder,self.p=folder,p
    def __truediv__(self,name):
        if name==self.p.name:return self.p
        if name in ("power-geometry.json","power-audit.json"):return E/name
        assert name.startswith("tray-copper-power-") and name.endswith(".npz")
        return self.folder/name


@contextmanager
def circuit(folder,h,mode):
    main=stack.control(KEY)
    old=staging.guard()
    stamp={p:sha(p) for p in sources()}
    with study.board() as p,TemporaryDirectory(dir=staging.CACHE,prefix="wider-loss-") as path:
        store=Path(path)
        signed=combine(store)
        geo=read(E/"power-geometry.json")
        record=grid.verify(folder/"discharge",p)
        def confirm(key):
            assert key==KEY and sha(stack.WIDE)==main["pcb_hash"]
            assert sha(p)==record["stats"]["pcb_hash"]==geo["pcb_hash"]
            assert all(sha(store/k)==v for k,v in signed.items())
            return main
        def power(where):
            assert where==folder
            return Stage(folder/"discharge",p),p,geo,record
        with (patch.object(stack,"POWER",p),patch.object(stack,"control",confirm),
              patch.object(stack.relief,"control",power),patch.object(stack.relief.build,"STORE",store),
              stack.circuit(folder,float(h),mode,KEY)as pair):
            yield pair
    assert not store.exists() and stack.control(KEY)==main and staging.guard()==old
    assert all(sha(p)==v for p,v in stamp.items())


if __name__=="__main__":
    assert __debug__
    with circuit(Path(sys.argv[1]),2.,"target")as (model,rows):
        print("discharge_inputs.py",model.n,model.t.plan,list(rows),flush=True)
