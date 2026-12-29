"""Use KiCad to read the real diode pin centers and filled areas for the Power mesh."""
from pathlib import Path
import hashlib,json,sys
import pcbnew as k
HERE=Path(__file__).resolve().parent
E=HERE/"evidence"
L=HERE.parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())


def measure(board_file):
    approval=read(E/"discharge.json")
    assert sha(board_file)==approval["trial"]==read(L/"can-redundancy/evidence/wide-032.json")["native"]
    baseline=read(L/"clearance/evidence/power-geometry.json")
    assert baseline["pcb_hash"]==approval["source"]
    b=k.LoadBoard(str(board_file))
    by={p.GetReference():p for p in b.GetFootprints()}
    assert set(by)==set(baseline["parts"]) and len(by)==212
    diffs=[]
    for ref,f in by.items():
        r=baseline["parts"][ref]
        x,y=k.ToMM(f.GetPosition())
        a=f.GetOrientationDegrees()
        if abs(x-r["origin"][0])+abs(y-r["origin"][1])+abs((a-r["origin"][2]+180)%360-180)<.00002:
            continue
        assert ref in ("D510","D511"),(ref,x,y,a,r["origin"])
        diffs.append(ref)
        r["origin"]=[x,y,a]
        fp=f.GetBoundingBox(False,False)
        r["box"]=list(k.ToMM(fp.GetOrigin()))+list(k.ToMM(fp.GetEnd()))
        for pad in f.Pads():
            entry,=[z for z in r["pads"] if z[0]==pad.GetNumber()]
            assert pad.GetNetname()==entry[1] and list(k.ToMM(pad.GetSize()))==entry[4:6]
            assert list(k.ToMM(pad.GetDrillSize()))==entry[7:9]
            entry[2:4]=list(k.ToMM(pad.GetPosition()))
            assert abs(entry[2]-x)+abs(entry[3]-y)<.0001 or pad.GetNumber()=="2"
    assert sorted(diffs)==["D510","D511"]
    planes=[]
    for zone in b.Zones():
        if zone.GetIsRuleArea():continue
        assert zone.GetFilledArea()>0
        planes.append(dict(layer=b.GetLayerName(zone.GetLayer()),name=zone.GetNetname(),
            filled_mm2=round(zone.GetFilledArea()*1e-12,4)))
    via=sum(isinstance(t,k.PCB_VIA) for t in b.GetTracks())
    assert (via,len(b.GetTracks())-via)==(79,1037)
    doc=dict(vias=via,tracks=1037,pcb_hash=sha(board_file),source=sha(Path(__file__)),parts=212,
             planes=sorted(planes,key=lambda v:v["layer"]),release=False,hardware_verified=False)
    baseline.update(pcb_hash=doc["pcb_hash"],unchanged_rows_from=approval["source"],audit_hash=sha(E/"discharge.json"))
    return {"power-audit.json":doc,"power-geometry.json":baseline}


if __name__=="__main__":
    assert __debug__
    out=measure(Path(sys.argv[1]))
    for name,data in out.items():
        dest=E/name
        if "--check" in sys.argv:assert read(dest)==data
        else:dest.write_text(json.dumps(data,indent=1,allow_nan=False)+"\n")
    print("native_thermal.py",len(out["power-audit.json"]["planes"]),"zones, two new centers",flush=True)
