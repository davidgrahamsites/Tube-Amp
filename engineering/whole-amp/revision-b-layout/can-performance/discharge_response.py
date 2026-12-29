"""Recalculate both can injection responses on the modified stack at fixed load current."""
from pathlib import Path
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch
import sys,gc
from discharge_heat import fit,match,manifest,sha,read,study,heat,E,L
import review_can_ports as ports


def capture(folder,mode,h,tag):
    active=study.check()
    old,path,s,baseline=match(folder,mode,h,tag,"nominal",active)
    doc=read(path)
    assert doc["inputs"]==manifest() and doc["basis"]==sha(old)
    assert doc["boards"]==dict(baseline["boards"],power=active["trial"])
    assert not (doc["release"] or doc["operation_authorized"] or doc["hardware_verified"])
    assert doc["circuit"]==baseline["circuit"] and doc["bridge_input"]==baseline["bridge_input"]
    assert doc["fields_hash"]==sha(path.with_suffix(".npz"))
    assert (doc["mode"],doc["step_mm"],doc["signal"],doc["state"])==(mode,h,tag,"nominal")
    _,event,origin=heat.inputs(folder,tag)
    assert event is None and len(origin)==1
    result=doc["result"]
    assert abs(result["conservation_error_W"])<1.e-6 and result["max_residual_W"]<1.e-8
    files=[old,*origin,Path(__file__),Path(ports.__file__),Path(ports.plan.__file__),ports.plan.PROOF]
    return result,s,{**doc["inputs"],**heat.hashes(files)},origin[0]


def circuit(folder,h,mode,key):
    assert key=="wide"
    return fit.circuit(folder,h,mode)


def run(folder,job,verify):
    def save(address,record):
        assert address.parent==E and not address.exists()
        source=folder/"discharge"/f'review-wide-{record["mode"]}-{record["step_mm"]:g}-{record["signal"]}-nominal.json'
        heat.dump(address,dict(record,heat_hash=sha(source),board=study.check()["trial"],operation_authorized=False))
    with (patch.object(ports,"capture",capture),patch.object(ports,"E",E),
          patch.object(ports,"stack",SimpleNamespace(circuit=circuit)),patch.object(ports,"dump",save)):
        ports.run(folder,job,verify)
    mode,step,*items=job.split(":")
    for tag in items[0].split(",")if items else ports.FIRST:
        data=read(E/f"review-cans-{mode}-{float(step):g}-{tag}.json")
        src=folder/"discharge"/f"review-wide-{mode}-{float(step):g}-{tag}-nominal.json"
        assert not data["operation_authorized"] and study.check()["trial"]==data["board"]
        assert sha(src)==data["heat_hash"]


if __name__=="__main__":
    assert __debug__
    for job in sys.argv[2:]:
        if job!="--check":
            run(Path(sys.argv[1]),job,"--check"in sys.argv)
            gc.collect()
