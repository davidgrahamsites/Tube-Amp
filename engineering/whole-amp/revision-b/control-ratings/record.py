"""Reconcile the four control sets against sealed B, mainland parts and saved thermal rows."""
import json
import sys
from hashlib import sha256
from pathlib import Path
import lands
import ratings as calc

HERE=Path(__file__).resolve().parent
R=HERE.parent
W=R.parent
B=W/"return-carrier/revision-b"
Y=B/"analysis"
E=Y/"evidence"
OUT=HERE/"results.json"


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_text())


def sellers(main,prior,alt):
    raw={item["product"]["productCode"]:item for item in main["offers"]+prior["offers"]+[alt]}
    data={}
    for model,code in list(calc.PARTS.values())+[("RT0603BRD075K1L","C122969"),("RT0603BRD0710KL","C95204")]:
        doc=raw[code]
        d=doc["product"]
        assert d["productModel"]==model and d["encapsulationModel"]=="0603"
        assert "±0.1% 100mW" in d["productName"] and d["minBuyNumber"]==1
        assert d["theRatio"]==(5 if model.startswith("PTFR") else 20)
        assert doc["url"].startswith("https://item.szlcsc.com/") and doc["page_price_CNY"]>0
        assert doc["as_of_utc"].startswith("2026-12-26")
        data[code]=dict(model=model,increment=d["theRatio"],each_CNY=doc["page_price_CNY"],
                        as_of_utc=doc["as_of_utc"],url=doc["url"],sheet=doc["maker_sheet"])
    assert len({v["sheet"] for v in data.values()})==2
    return data


def sources():
    files={}
    def keep(p):
        files[str(p.relative_to(W))]=sha(p)
        return p
    for fn in ("record.py","lands.py","ratings.py","alternate.py"):
        keep(HERE/fn)
    seal=read(keep(B/"evidence/seal.json"))
    native=keep(B/"board/T05_Return.kicad_pcb")
    project=keep(B/"board/T05_Return.kicad_pro")
    intent=keep(B/"evidence/intent.json")
    for p in (native,project):
        assert seal["files"][p.name]==sha(p)
    assert seal["evidence"][intent.name]==sha(intent)
    board=read(intent)
    assert {ref for ref,v in board.items() if v["fields"]["Trial part"].startswith("PTFR")}=={"R3","R4","R6","R15"}
    for ref,r in zip(("R3","R4","R6",*calc.REFS),(43200,5100,10000,*calc.SETS["B"],33000)):
        v=board[ref]
        assert (v["fields"]["Trial part"],v["fields"]["China code"])==calc.PARTS[r]
        assert v["footprint"]=="Resistor_SMD:R_0603_1608Metric"
    layout=lands.check(native.read_text(),read(project))
    for ref,v in layout["positions"].items():
        assert v["nets"]==board[ref]["pins"]
    offers=sellers(read(keep(R/"bridge-support/offers.json")),read(keep(R/"return-duration/resistors.json")),
                   read(keep(HERE/"alternate.json")))
    control=read(keep(R/"control-margin/results.json"))
    for key,v in control["source_sha256"].items():
        assert sha(W/key)==v
    prod=read(keep(E/"board-loads.json"))
    for key,v in prod["inputs"].items():
        assert sha(W/key)==v
    thin=read(keep(E/"material-thin.json"))
    assert thin["foil_mm"]==[.06,.015,.015,.06]
    trays={}
    for step,count in ((1,288),(.5,20),(.25,20),(.125,4)):
        doc=read(keep(E/f"tray-thin-{step:g}-restricted.json"))
        assert doc["step_mm"]==step and doc["mode"]=="thin" and doc["environment"]=="restricted"
        assert not doc["release"] and not doc["hardware_verified"]
        assert doc["air_C"]==50 and doc["h_W_m2K"]==[3,2]
        assert doc["geometry"]==thin["inputs"] and doc["geometry"][native.name]==sha(native)
        for name,v in doc["inputs"].items():
            parent={"plate.py":B.parent/"thermal","trays_b.py":Y}.get(name,E)
            assert sha(parent/name)==v
        trays[step]=doc["results"]
        assert len(trays[step])==count
    rows={k:v for k,v in prod["results"].items()if k.startswith("thin-")}
    assert rows.keys()==trays[1].keys() and trays[.125].keys()<trays[.25].keys()==trays[.5].keys()
    analysis=calc.assess(rows,trays,control["cases"])
    return dict(scope="Offline control stress and fixed-origin land study only",hardware_verified=False,
                release=False,order=False,sha256=files,listings=offers,layout=layout,results=analysis)


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Enable assertions")
    d=sources()
    data=json.dumps(d,indent=1,sort_keys=True,allow_nan=False,ensure_ascii=False)+"\n"
    if sys.argv[1:]==["--save"]:OUT.write_text(data)
    elif len(sys.argv)>1:raise SystemExit("Unexpected option")
    assert OUT.read_text()==data
    print("Verified sealed T05-B, 8 listings, 288 loads, 332 grid rows and 18 paired land checks.")
