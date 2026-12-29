"""Identify the physically strapped channel separately from the right-channel-on load test."""
from pathlib import Path
from hashlib import sha256
import json,sys
import sexpdata as sexp

ROOT=Path(__file__).resolve().parents[2]/"return-carrier"
LINKS=(("C13","BSPL","24","OUTPL","23","L1"),("C14","BSNL","20","OUTNL","21","L2"),
       ("C15","BSPR","30","OUTPR","29",None),("C16","BSNR","26","OUTNR","27",None))
PINS={"1":"MODE_BD","4":"GND","5":"GND","10":"LINP","11":"LINN","12":"MUTE"}


def sha(f):return sha256(f.read_bytes()).hexdigest()
def read(f):return json.loads(f.read_bytes())


def group(tree,tag):
    return [v for v in tree if isinstance(v,list) and v and str(v[0])==tag]


def copper(board):
    top=sexp.loads(board.read_text())
    result={}
    for f in group(top,"footprint"):
        ref,=[item[2]for item in group(f,"property")if item[1]=="Reference"]
        assert ref not in result
        result[ref]={}
        for pad in group(f,"pad"):
            name=pad[1]
            if not name:continue
            net=group(pad,"net")
            assert len(net)<=1
            value=net[0][1]if net else ""
            if name in result[ref]:assert value==result[ref][name]
            result[ref][name]=value
    scoped={}
    for nets in result.values():
        for pin,full in nets.items():
            key=full.rsplit("/",1)[-1]
            if key in set(PINS.values())|{name for x in LINKS for name in (x[1],x[3])}:
                expected="" if key=="GND" else "/03    Left input and controls/" if key in PINS.values() else "/04    Bridge and low winding/"
                assert full==expected+key
                assert scoped.setdefault(key,full)==full
                nets[pin]=key
    return result


def validate(rev):
    root=ROOT/("revision-"+rev)
    e=root/"evidence"
    s=read(e/"seal.json")
    assert not s["hardware_verified"] and not s["release"]
    assert all(sha(e/f)==v for f,v in s["evidence"].items())
    assert all(sha(root/"board"/f)==v for f,v in s["files"].items())
    drc=read(e/"drc.json")
    assert all(not drc[k] for k in ("violations","schematic_parity","unconnected_items"))
    d=read(e/"intent.json")
    assert d==read(e/"identity.json")["components"] and len(d)==61
    board=root/"board/T05_Return.kicad_pcb"
    actual=copper(board)
    unit=d["U2"]
    assert unit["value"]=="TPA3128D2DAPR"
    endpoints={}
    for k,v in PINS.items():assert unit["pins"][k]==actual["U2"][k]==v
    for ref,drive,bootstrap,out,pin,choke in LINKS:
        assert unit["pins"][bootstrap]==drive and unit["pins"][pin]==out
        assert d[ref]["value"]=="220n" and d[ref]["pins"]=={"1":drive,"2":out}
        for name,which,land in [(drive,bootstrap,"1"),(out,pin,"2")]:
            expected=["U2."+which,ref+"."+land]
            if name==out and choke:expected.append(choke+".1")
            for source in (actual,{k:r["pins"]for k,r in d.items()}):
                nodes=[r+"."+p for r,n in source.items()for p,v in n.items() if v==name]
                assert sorted(nodes)==sorted(expected),(name,nodes,expected)
            endpoints[name]=sorted(nodes)
    return dict(kicad=sha(board),identity=sha(e/"identity.json"),seal=sha(e/"seal.json"),
        pins=PINS,links=endpoints,right_grounded=True,hardware_verified=False,release=False)


def both():
    records={k:validate(k)for k in "bc"}
    assert records["b"]["links"]==records["c"]["links"] and records["b"]["kicad"]!=records["c"]["kicad"]
    return records


if __name__=="__main__":
    assert __debug__
    for k,x in both().items():print("pin_contract.py",k,x["pins"],x["links"])
