"""Package changes to the existing heat fields without making a second copy of the earlier maps."""
from pathlib import Path
from unittest.mock import patch
import sys,base64,zlib,json
import numpy as np
import discharge_report as report
from discharge_report import heat,L,E,read,sha,PROJECT,REPORT
sys.path.insert(0,str(L/"reader"))
import review_fields as fields
import review_sections as sections

OUT=E/"map-changes.js"
MODES=fields.MODES


class Maps:
    parent=L
    def __init__(self,folder):self.folder=folder/"discharge"
    def __truediv__(self,n):
        assert n.startswith("review-wide-")
        return self.folder/n


def decode(q):
    return np.frombuffer(zlib.decompress(base64.b64decode(q["raw"])),dtype="<u2").reshape(q["h"],q["w"])


def encode(row,old):
    with np.load(old.with_suffix(".npz"),allow_pickle=False)as source:
        for b,maps in row["fields"].items():
            for side,tile in maps.items():
                baseline=source[b+"_"+side]
                prev=np.where(np.isnan(baseline),65535,np.rint(baseline*100.)).astype("<u2")
                current=decode(tile)
                assert current.shape==prev.shape
                delta=np.subtract(current,prev,dtype="<u2")
                tile["raw"]=base64.b64encode(zlib.compress(delta.tobytes(),8)).decode("ascii")
                tile["changed"]=int(np.count_nonzero(delta))
                assert np.array_equal(np.add(prev,decode(tile),dtype="<u2"),current)


def layout():
    boards=dict(fields.BOARDS,power=("Power and Control",E/"power-geometry.json",PROJECT))
    with patch.object(fields,"BOARDS",boards):return fields.layout()


def build(folder,preview):
    active,signature=report.identify()
    target=Maps(folder)
    geometry=layout()
    assert geometry["power"]["hash"]==active["trial"]
    inputs=read(sections.INPUT)
    assert inputs["plan"]==fields.plan.validate(inputs["records"],fields.plan.reference())
    assert not inputs["hardware_verified"] and not inputs["release"]
    assert all(sha(heat.E/k)==v for k,v in inputs["sources"].items())
    for k,d in inputs["records"].items():
        assert d["boards"]["power"]==active["source"]
        d["boards"]["power"]=active["trial"]
    groups=sections.sections(geometry,inputs["records"])
    sources={}
    loads=fields.speaker.inputs()
    data=[]
    summary=[]
    if not preview:
        doc=read(REPORT)
        assert doc["inputs"]==signature and doc["before"]==active["source"] and doc["after"]==active["trial"]
        assert doc["code"]==sha(Path(report.__file__)) and len(doc["rows"])==107
        expected={(x["mode"],x["signal"]):x for x in doc["rows"]if x["h"]==.5 and x["state"]=="nominal"}
        assert len(expected)==48
    with patch.object(fields,"E",target),patch.object(sections,"E",target):
        for key in fields.plan.TAGS:
            modes=[m for m in MODES if (target/f"review-wide-{m}-0.5-{key}-nominal.json").is_file()] if preview else MODES
            if not modes:continue
            for mode in modes:
                new=fields.load(geometry,sources,mode,.5,key,"nominal",inputs,loads)
                old=heat.E/new["file"]
                prev=read(old)
                row=read(target/new["file"])
                assert prev["fields_hash"]==sha(old.with_suffix(".npz"))
                assert row["basis"]==sha(old) and row["inputs"]==signature and row["circuit"]==prev["circuit"]
                if not preview:assert new["receipt"]==expected[mode,key]["receipt"]
                encode(new,old)
                new["basis"]=sha(old)
                new["file"]="../can-performance/evidence/heat.json"
                data.append(new)
            summary.append((key,sections.record(key,inputs["records"][key],groups,modes)))
            if preview and len(summary)>=2:break
    if not preview:assert len(data)==48 and len(summary)==24 and len(groups)==50
    assert len(data)>0
    receipts=dict(before=active["source"],after=active["trial"],basis=sha(fields.DATA),
        components=sha(sections.INPUT),adapter=sha(Path(fields.__file__)),sections=sha(Path(sections.__file__)),
        report=None if preview else sha(REPORT),factory=sha(Path(__file__)))
    x=dict(release=False,operation_authorized=False,hardware_verified=False,pilot=preview,source=receipts,
           boards=geometry,records=data,groups=groups,loads=dict(summary))
    return "window.dischargeChanges="+json.dumps(x,allow_nan=False,separators=(",",":"),ensure_ascii=False)+";\n"


if __name__=="__main__":
    assert __debug__
    pilot="--pilot"in sys.argv
    data=build(Path(sys.argv[1]),pilot)
    if not pilot:
        if "--check"not in sys.argv:OUT.write_text(data)
        assert OUT.read_text()==data
    print("discharge_view.py","pilot"if pilot else "all",len(data),flush=True)
