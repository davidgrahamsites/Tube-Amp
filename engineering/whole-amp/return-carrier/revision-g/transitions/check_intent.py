"""Read the live T05-G intent separately. Never feed its volatile hash into frozen study products."""
from pathlib import Path
import sys


def check():
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
    from intent_g import target
    rows,refs=target()
    for k,value,nets in [
        ("R35","100",["RAMP","RAMP_C"]),("C33","220n",["RAMP_C","GND"]),
        ("C30","1u",["RAW","GND"]), ("D2","1N4148W-7-F",["CHARGE","RAW"]),
        ("R121","5k1",["VP","IN3"]), ("R11","102k",["SD_DRV","SDZ"]),
        ("U12","TPS70933DBVR",["IN3","GND","","","V3"])]:
        row=rows[k]
        assert row["value"]==value and [row["pins"][str(i+1)] for i in range(len(nets))]==nets, k
    for ref in ("C21","C24","C27","C28"):
        row=rows[ref]
        assert row["value"]=="330u" and row["fields"]["China code"]=="C165678"
        assert row["pins"]=={"1":"VP","2":"GND"}
    for j in range(5):
        part=rows[f"C{100+j}"]
        assert part["value"]=="100u" and part["pins"]=={"1":"VA","2":"GND"}
    for branch in "ABC":
        one=rows[refs[f"RA{branch}A"]]
        two=rows[refs[f"RA{branch}B"]]
        assert one["pins"]["1"]=="CHARGE" and two["pins"]["2"]=="VA"
        assert one["pins"]["2"]==two["pins"]["1"]
        for part in (one,two):
            assert part["value"]=="499"
            assert part["fields"]["Trial part"]=="ERA-8AEB4990V"
            assert part["fields"]["China code"]=="C2075213"
    assert all(rows[f"R{j}"]["value"]=="1k1" for j in range(158,166))
    pins=rows["U5"]["pins"]
    assert rows["U5"]["value"]=="LM73100RPWR"
    assert [pins[k] for k in "3 4 5 6 7 8 9 10".split()]==["","GND","RAW","VP","RAMP","GND","GND",""]
    divider=[(k,v) for k,v in rows.items() if k.startswith("R") and 30<=int(k[1:])<=37 and k!="R35"]
    node="RAW"
    taps={}
    values=[]
    for i in range(len(divider)):
        key,item=next((k,v) for k,v in divider if v["pins"]["1"]==node)
        node=item["pins"]["2"]
        values.append(item["value"])
        taps[node]=i+1
    assert node=="GND"
    assert taps[pins["1"]] in (4,5)
    if "C34" in rows:
        assert rows["C34"]["pins"]==rows["C33"]["pins"] and rows["C34"]["value"]=="220n"
        assert values==["100k"]*4+["33k"]*3 and taps[pins["1"]]==5 and taps[pins["2"]]==6
        version="dual"
    else:
        assert values==["100k"]*5 and pins["2"]=="GND" and taps[pins["1"]]==4
        version="single"
    net=[(v["value"],set(v["pins"].values())) for k,v in rows.items() if k.startswith("R")]
    count=sum(m=="267" and n=={"IOUT","IREF"} for m,n in net)
    assert count in (2,4)
    return version,count


if __name__=="__main__":
    print("Live T05-G slew capacitors and output resistors",check())
