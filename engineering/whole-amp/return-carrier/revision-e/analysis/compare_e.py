"""Compare matched solder interfaces. Report the signed changes and the worst mismatch."""
from pathlib import Path
import sys,json,hashlib
HERE=Path(__file__).resolve().parent
HERE_TARGET=HERE/"evidence"
PARENT=HERE.parents[1]/"revision-d/analysis/evidence"
NATIVE=Path("board/T05_Return.kicad_pcb")
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def compare():
    paths=[p.name for p in sorted(HERE_TARGET.glob("tray-*.json"))]
    assert len(paths)==16
    results=[]
    count=0
    for name in paths:
        before,after=(read(f/name)for f in (PARENT,HERE_TARGET))
        for base,doc in ((PARENT,before),(HERE_TARGET,after)):
            assert doc["geometry"][NATIVE.name]==sha(base.parents[1]/NATIVE)
            assert doc["inputs"]["board-loads.json"]==sha(base/"board-loads.json")
            assert not doc["hardware_verified"] and not doc["release"]
        assert all(before[k]==after[k] for k in ("mode","step_mm","environment","air_C","h_W_m2K"))
        a,b=before["results"],after["results"]
        assert a.keys()==b.keys() and before["hottest"]==after["hottest"]
        peak,contacts,power=[],[],[]
        for label,entry in a.items():
            r=b[label]
            assert set(entry["terminals"])|{"R17"}==set(r["terminals"]) and len(r["terminals"])==58
            for obj in (entry,r):
                assert abs(sum(obj["faces_W"].values())-obj["total_W"])<1.e-7
                assert max(abs(z["down_W"]-z["up_W"]-z["net_W"]) for z in obj["through"])<1.e-7
            peak.append((r["max_C"]-entry["max_C"],label))
            power.append((r["total_W"]-entry["total_W"],label))
            for ref,v in r["terminals"].items():
                if ref=="R17":continue
                contacts.append((v["peak_C"]-entry["terminals"][ref]["peak_C"],label,ref))
            count+=len(entry["terminals"])
        largest=lambda data:max(data,key=lambda x:abs(x[0]))
        results.append(dict(file=name,d=sha(PARENT/name),e=sha(HERE_TARGET/name),n=len(a),step_mm=before["step_mm"],
                max_peak_delta_K=largest(peak),max_pad_delta_K=largest(contacts),max_power_delta_W=largest(power)))
    assert sum(r["n"] for r in results)==1328 and count==75696
    s=read(HERE_TARGET/"board-loads.json")["results"]
    t=read(PARENT/"board-loads.json")["results"]
    assert len(t)==576 and s.keys()==t.keys()
    # The U2 idle allocation removes the newly mapped copper loss. Isolate that small change.
    assert all(row["parts_W"]["R17"]==0 and not row["R17_normal_bias_included"] and not row["power_loss_fault_included"]for row in s.values())
    shifts=[(abs(v-t[k]["parts_W"][ref]),ref) for k,row in s.items() for ref,v in row["parts_W"].items()if ref!="R17"]
    assert all(ref=="U2" or d==0 for d,ref in shifts) and max(shifts)[0]<1.e-7
    return dict(max_assignment_change_W=max(shifts)[0],pairs=1328,pad_pairs=count,results=results,code=sha(Path(__file__)),release=False,hardware_verified=False)


if __name__=="__main__":
    assert __debug__
    target=HERE_TARGET/"thermal-difference.json"
    doc=compare()
    content=json.dumps(doc,indent=1,allow_nan=False)+"\n"
    if "--check" in sys.argv:assert target.read_text()==content
    else:target.write_text(content)
    print("compare_e.py",doc["pairs"],doc["pad_pairs"],max(abs(r["max_power_delta_W"][0]) for r in doc["results"]))
