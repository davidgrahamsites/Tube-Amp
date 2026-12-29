"""Compare all 107 previous three-board heat cases at unchanged electrical drive."""
from pathlib import Path
from collections import Counter
import json,sys,gc
import numpy as np
import discharge_inputs as fit
from discharge_inputs import heat,study,E,L,sha,read,stack
import review_cases as selection
HOT="325-drive-64"
TESTS=("nominal","thin","close")


def jobs(mode,h):
    assert mode in ("target","shielded") and h in (.5,1.,2.)
    if h==2.:
        assert mode=="target"
        tags=[HOT]
    else:tags=selection.TAGS
    return [(tag,"nominal")for tag in tags]+[(HOT,x)for x in TESTS[1:]]


def locations(folder,mode,h,tag,state):
    target=f"review-wide-{mode}-{h:g}-{tag}-{state}"
    return heat.E/(target+".json"),folder/"discharge"/(target+".json")


def match(folder,mode,h,tag,state,active):
    old,save=locations(folder,mode,h,tag,state)
    s,event,origin=heat.inputs(folder,tag)
    assert event is None
    earlier=read(old)
    assert earlier["circuit"]==heat.full(s) and earlier["bridge_input"]==heat.sha_bytes(s.bridge)
    assert earlier["boards"]==dict(main=sha(stack.WIDE),power=active["source"],reverb=sha(heat.pcb("reverb")))
    assert earlier["layout"]=="wide" and earlier["state"]==state and earlier["step_mm"]==h
    assert earlier["mode"]==mode and earlier["signal"]==tag and not earlier["release"] and not earlier["hardware_verified"]
    assert earlier["fields_hash"]==sha(old.with_suffix(".npz"))
    assert earlier["inputs"]==heat.hashes(heat.dependencies("wide",origin))
    return old,save,s,earlier


def compare(folder,mode,h,tag,state,active,signature,pair=None):
    old,path,s,original=match(folder,mode,h,tag,state,active)
    where=path.with_suffix(".npz")
    base=dict(boards=dict(original["boards"],power=active["trial"]),layout="discharge",
            inputs=signature,basis=sha(old),bridge_input=original["bridge_input"],signal=tag,
            circuit=original["circuit"],state=state,mode=mode,step_mm=h,hardware_verified=False,
            operation_authorized=False,release=False)
    if pair is not None and not path.exists():
        result,fields=heat.calculate(*pair,s,state)
        np.savez_compressed(where,**fields)
        obj=dict(**base,result=result,fields_hash=sha(where))
        temp=path.with_suffix(".part")
        temp.write_text(json.dumps(obj,allow_nan=False,separators=(",",":"))+"\n")
        temp.replace(path)
    data=read(path)
    assert all(data[k]==v for k,v in base.items())
    r=data["result"]
    assert abs(r["watts"]["device"]-original["result"]["watts"]["device"])<1.e-9
    assert abs(r["conservation_error_W"])<1.e-6 and r["max_residual_W"]<1.e-8
    assert abs(r["watts"]["net_in"]-r["watts"]["net_out"])<1.e-6
    assert len(r["land_C"])==432 and len(r["devices"])==10 and len(r["heat_flow"])==3
    assert set(r["land_C"])==set(original["result"]["land_C"])
    assert data["fields_hash"]==sha(where)
    with np.load(where,allow_pickle=False) as fields:
        assert len(fields.files)==6
        for which,q in r["heat_flow"].items():
            assert q["cell_balance_error_W"]<1.e-8 and q["tile_balance_error_W"]<1.e-8
            for side in ("front","back"):
                temp=fields[which+"_"+side]
                assert np.isfinite(temp).any() and abs(float(np.nanmax(temp))-r["board"][which][side]["peak_C"])<.0001
    print("discharge_heat.py verified",mode,h,tag,state,
          [round(r["land_C"][k]["peak_C"],4)for k in ("C29","C30","D510","D511","R501","R546")],
          round(r["board"]["power"]["peak_C"],5),r["conservation_error_W"],flush=True)
    return data


def manifest():
    return heat.hashes([Path(__file__),Path(selection.__file__),*fit.sources()])


def run(folder,mode,h,verify):
    active=study.check()
    signature=manifest()
    items=jobs(mode,h)
    if verify:
        for tag,state in items:compare(folder,mode,h,tag,state,active,signature)
    else:
        with fit.circuit(folder,h,mode) as pair:
            for tag,state in items:compare(folder,mode,h,tag,state,active,signature,pair)
    assert signature==manifest() and study.check()==active


if __name__=="__main__":
    assert __debug__
    for job in sys.argv[2:]:
        if job=="--check":continue
        mode,h=job.split(":")
        run(Path(sys.argv[1]),mode,float(h),"--check" in sys.argv)
        gc.collect()
