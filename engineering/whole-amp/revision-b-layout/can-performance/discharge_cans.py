"""Use the independent C30 port solutions to evaluate case temperatures at the original fixed loads."""
from pathlib import Path
from unittest.mock import patch
import json,sys
import discharge_response as response
from discharge_response import E,L,read,sha,study,heat,ports
import can_review as rev
import can_sides as side
sys.path.insert(0,str(L/"reader"))
import reservoir_inputs as ui

JOINED=E/"case-runs.json"
SPLIT=E/"case-paths.json"
READER=E/"case-inputs.js"


class Basis:
    parent=L
    parents=heat.E.parents
    def __truediv__(self,name):
        if name.startswith("review-cans-"):return E/name
        assert name.startswith("loss-") and name.endswith(".json")
        return heat.E/name


def source(root,steps):
    init=study.check()
    inputs=response.manifest()
    for h in steps:
        for mode in rev.COOLING:
            for k in ports.plan.TAGS:
                old=read(E/f"review-cans-{mode}-{h:g}-{k}.json")
                assert old["board"]==init["trial"] and not old["operation_authorized"]
                assert all(old["inputs"][f]==v for f,v in inputs.items())
                assert old["inputs"][str(Path(response.__file__).relative_to(L.parent))]==sha(Path(response.__file__))
                path=root/"discharge"/f"review-wide-{mode}-{h:g}-{k}-nominal.json"
                assert old["heat_hash"]==sha(path)
                doc=read(path)
                assert old["circuit"]==doc["circuit"] and doc["inputs"]==inputs
                assert old["response"]["start_C"][:2]==[doc["result"]["land_C"][ref]["mean_C"]for ref in rev.model.CANS]
    return {"solver":sha(Path(__file__)),"board":init["trial"],"heat":inputs,
           "response":sha(Path(response.__file__)),"operation_authorized":False}


def evaluate(root,steps):
    sig=source(root,steps)
    with patch.object(rev,"E",Basis()):joined=rev.run(steps)
    split=side.overview([side.compare(r)for r in joined["rows"]])
    assert joined["trials"]==7776*len(steps) and split["trials"]==38880*len(steps)
    assert joined["direct_difference_K"]<1.e-5 and joined["max_residual_W"]<1.e-9
    assert joined["balances_W"]<1.e-6 and split["worst_error_W"]<1.e-9
    assert split["maximum_difference_K"]<1.e-8
    assert source(root,steps)==sig
    print("discharge_cans.py",joined["trials"],split["trials"],joined["over_by_area"],flush=True)
    return dict(**joined,**sig),dict(**split,**sig)


def render():
    with (patch.object(rev,"OUT",JOINED),patch.object(side,"OUT",SPLIT),patch.object(ui,"E",Basis())):
        data=ui.prepare(rev.STEPS)
    assert data.startswith("window.reservoirInputs=")
    assert data.count('"reference":"review-cans-')==96
    return data.replace('"reference":"review-cans-','"reference":"../can-performance/evidence/review-cans-')


def run(root,check):
    a,b=evaluate(root,rev.STEPS)
    def save(f,data):
        if not check:f.write_text(json.dumps(data,allow_nan=False,indent=1)+"\n")
        assert read(f)==data
    save(JOINED,a)
    b["inputs"]={p.name:sha(p)for p in (JOINED,Path(side.__file__),Path(rev.__file__))}
    save(SPLIT,b)
    page=render()
    if not check:READER.write_text(page)
    assert READER.read_text()==page
    print("discharge_cans.py",len(page),sha(READER),flush=True)


if __name__=="__main__":
    assert __debug__
    folder=Path(sys.argv[1])
    if "--coarse" in sys.argv:evaluate(folder,(1.,))
    else:run(folder,"--check"in sys.argv)
