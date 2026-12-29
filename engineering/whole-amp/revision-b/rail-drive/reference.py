"""Check every matching 15 V row from the board owner before producing the high rail comparisons."""
from pathlib import Path
from types import SimpleNamespace
from math import isclose
import sys
import json
import numpy as np
import rail_drive as rd


def compact(thin):
    # Read the exact terminal resistance matrices. Full tile arrays are optional for this stage.
    mode="thin" if thin else "nominal"
    files,items={},{}
    for f in ("signal-"+mode,"junctions","rail-GND-"+mode+"-80","rail-BENCH_15V-"+mode+"-80"):
        p=rd.Y/"evidence"/(f+".json")
        doc=rd.read(p)
        files[p.name]=rd.sha(p)
        assert doc["board"]==rd.sha(rd.BOARD) and not doc["release"] and not doc["hardware_verified"]
        if f=="junctions":
            row,=[r for r in doc["rows"] if r["mode"]==mode and r["pitch_mm"]==.035]
            groups={"LO_"+leg:row["legs"][leg]["junction"] for leg in "PN"}
        else:
            groups=doc["groups"]
        for name,r in groups.items():
            assert name not in items
            items[name]=SimpleNamespace(terminals=r["sinks"],r=np.asarray(r["terminal_ohm"]))
    assert len(items)==30 and files.items()<=rd.checked()["electrical"].items()
    return SimpleNamespace(items=items,mode=mode,files=files)


def compare(a,b):
    if type(a)==dict:
        assert set(a)==set(b)
        for k in a:compare(a[k],b[k])
    elif type(a)==float:
        assert isclose(a,b,rel_tol=1e-10,abs_tol=1e-12),(a,b)
    else:
        assert a==b,(a,b)


def verify(work,reader):
    baseline=rd.checked()["results"]
    selected={k:r for k,r in baseline.items() if r["foil"]==reader.mode and r["controls"] in rd.NAMES}
    assert len(selected)==144
    errors=[]
    for k,r in selected.items():
        item=rd.record(work,reader,drive="reference",endpoint=r["code"],khz=r["frequency_khz"],
                       feed=r["feed"],controls=r["controls"],contact="stress" if r["stress"] else "base")
        assert item.name==k
        row=json.loads(json.dumps(item.detail,allow_nan=False))
        row["active_15V_A"]=row["active_rail_A"]
        compare(r,{field:row[field]for field in r})
        errors.append(abs(r["total_board_W"]-row["total_board_W"]))
    return dict(rows=len(errors),max_change_W=max(errors))


if __name__=="__main__":
    assert __debug__
    for thin in (True,False):
        print("reference.py",thin,verify(Path(sys.argv[1]),compact(thin)),flush=True)
