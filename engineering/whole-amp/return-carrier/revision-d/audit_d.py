"""Audit T05-D against the two independently exported XML files and C pin contract."""
from pathlib import Path
from xml.etree import ElementTree as ET
import sys
import json
import lands_d as c
from lands_d import D, C, read
import electrical as old
from electrical import a, protected


def run(home,check):
    assert D.parents[2] not in home.parents and home.name=='carrier-d'
    expected=c.base.native_map(c.target())
    assert expected==read(home/"intent.json")
    assert protected.identities()==read(D/"evidence/protected.json")
    records={}
    for key in ("electrical","."):
        folder=home/key
        erc=read(folder/"erc.json")
        assert len(erc["sheets"])==5 and all(not s["violations"] for s in erc["sheets"])
        xml=ET.parse(folder/"request.xml")
        assert a.normalized(xml,expected)==expected
        records[key]=a.digest(folder/"request.xml")
    ref=read(C/"evidence/identity.json")
    assert all(row["pins"]==ref["components"][r]["pins"] for r,row in expected.items())
    assert sum(len(x["pins"]) for x in expected.values())==145
    anchors=a.symbols(home)
    tests=a.challenges(xml,expected)
    assert len(tests)==9
    files={p.name:a.digest(p) for p in home.glob("*.kicad_sch")}
    assert len(files)==5 and all('(rev "T05-D")' in (home/p).read_text() for p in files)
    report=dict(components=expected,checks=tests,no_connect=["U2.16"],xml_sources=records,
                symbol_anchors=anchors,schematic_hashes=files,pin_count=145,
                revision="T05-D",hardware_verified=False,release=False)
    if check:
        assert read(home/"identity.json")==json.loads(json.dumps(report))
    else:
        (home/"identity.json").write_text(json.dumps(report,indent=1,ensure_ascii=False)+"\n")
    print("audit_d.py",len(expected),"parts, 145 pins. Both exports verified against C connectivity.")


if __name__=="__main__":
    assert __debug__
    run(Path(sys.argv[1]).resolve(),"--check" in sys.argv)
