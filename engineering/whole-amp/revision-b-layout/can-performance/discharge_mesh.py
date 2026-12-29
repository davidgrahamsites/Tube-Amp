"""Extract the final eight-layer stack from its filled copper. Keep only sampled grids in the cache."""
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
import sys,json
from capture_board import L,E,read,sha
import discharge_board as study
sys.path.insert(0,str(L/"heat"))
import mesh
from adapter import load_board
RECORD=E/"stack.json"


@contextmanager
def binding(p):
    assert sha(p)==study.check()["trial"]
    assert all(read(E/f"power-{k}.json")["pcb_hash"]==sha(p) for k in ("geometry","audit"))
    assert read(E/"power-audit.json")["source"]==sha(Path(__file__).with_name("native_thermal.py"))
    def pcb(tag):
        assert tag=="power"
        return p
    with patch.object(mesh,"E",E),patch.object(mesh,"pcb",pcb),patch.object(mesh,"actual",lambda tag:load_board(pcb(tag))):
        yield


def verify(folder,p):
    r=read(RECORD)
    assert r["source"]==sha(Path(__file__)) and r["stats"]["pcb_hash"]==sha(p) and r["revision"]==mesh.version()
    assert not r["release"] and not r["hardware_verified"]
    with binding(p):
        for h in mesh.H:
            f=mesh.path(folder,"power",h)
            assert sha(f)==r["arrays"][f.name] and mesh.stamp("power")==r["stats"]["key"]
    return r


def build(folder,p):
    folder.mkdir(exist_ok=True,parents=True)
    with binding(p):
        record=mesh.build("power",folder)
        files=[mesh.path(folder,"power",h)for h in mesh.H]
    prev=read(folder.parent/"clearance/stack.json")["stats"]
    assert prev["pcb_hash"]==study.check()["source"]
    assert abs(record["net_area_mm2"]-prev["net_area_mm2"])<1.e-4 and record["plate_count"]==prev["plate_count"]
    diff={k:v-prev["layer_area_mm2"][k] for k,v in record["layer_area_mm2"].items()}
    doc=dict(stats=record,areas_vs_power_mm2=diff,source=sha(Path(__file__)),arrays={p.name:sha(p)for p in files},
              revision=mesh.version(),release=False,hardware_verified=False)
    RECORD.write_text(json.dumps(doc,indent=1,allow_nan=False)+"\n")


if __name__=="__main__":
    assert __debug__
    folder=Path(sys.argv[1])/"discharge"
    with study.board() as pcb:
        if "--check" not in sys.argv:build(folder,pcb)
        rec=verify(folder,pcb)
        print("discharge_mesh.py",rec["stats"]["plate_count"],rec["areas_vs_power_mm2"],flush=True)
