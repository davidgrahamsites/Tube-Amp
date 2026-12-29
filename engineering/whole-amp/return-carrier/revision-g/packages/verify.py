"""Check package choices against frozen study, store records and native lands."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

from package_map import BASE, RC, package_map, study, sources

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE / "evidence"
OFFERS = [RC / "offers.json", BASE / "return-safing/evidence/logic_offers.json",
          BASE / "return-safing/evidence/offers.json", BASE / "transition-fix/offers.json"]


def stock_records(mapping):
    count = Counter(r["mpn"] for r in mapping.values())
    offers = {}
    for path in OFFERS:
        for row in json.loads(path.read_bytes())["rows"]:
            model, record = row["model"], row["record"]
            if model not in count:
                continue
            assert model == record["productModel"]
            data = dict(mpn=model, code=record["productCode"], package=record["encapsulationModel"],
                        study_count=count[model], total=row["total"], ratio=record["theRatio"],
                        min=record["minBuyNumber"], checked=row["checked"], listing=row["page"],
                        sheet=row["sheet"] or "", evidence=str(path.relative_to(BASE)))
            if model in offers:
                assert offers[model]["code"] == data["code"]
                if offers[model]["checked"] >= data["checked"]:
                    continue
            offers[model] = data
    assert set(count) == set(offers) and len(offers) == 38
    for tag, (model, code, link) in sources().items():
        if tag == "switch":
            continue
        row = offers[model]
        assert (code, link) == (row["code"], row["listing"])
        assert link.startswith("https://item.szlcsc.com/") and code.startswith("C")
        assert row["total"] >= row["study_count"]
    return offers


def audit(mapping, board):
    assert len(mapping) == len(board) == 217 and set(mapping) == set(board)
    assert sum(len(x["pad"]) for x in mapping.values()) == 621
    assert set().union(*[set(x) for x in mapping.values()]) == {"footprint","mpn","pad","code","basis"}
    control = Counter(s["tag"] for s in board.values() if s["scope"] == "Control")
    expected = {r["tag"]: int(r["count"]) for r in csv.DictReader((RC/"parts-two.csv").read_text().splitlines())
                if r["tag"] != "switch"}
    assert control == expected and sum(control.values()) == 161
    for ref, src in board.items():
        part, nets = mapping[ref], src["pins"]
        if ref in ("D1", "D2"):
            assert part["pad"] == {"A":"2", "K":"1"}
            assert nets == {"A":"RAW", "K":"VP" if ref == "D1" else "CHARGE"}
        elif ref == "U10":
            assert part["pad"] == {"1":"1", "2":"2", "3":"3", "TAB":"2"}
            assert nets == {"1":"ISET", "2":"IOUT", "3":"VP", "TAB":"IOUT"}
        else:
            assert part["pad"] == {p:p for p in nets}
        if ref.startswith("DCL"):
            assert (nets["1"], nets["2"], nets["3"]) == (
                "GND", "VP", {"DCL1":"MODE_BD", "DCL2":"SDZ", "DCL12":"MUTE"}[ref])
        if ref.startswith("Q"):
            assert part["mpn"] in ("AO3400A","2N7002P,215","2N7002K-7")
            assert nets["2"] == {"Q1":"SINK_D","Q3":"CLAMP_D","Q4":"LED_RETURN",
                                 "Q5":"LED_RETURN"}.get(ref,"GND")
        if src["tag"] == "100u":
            assert nets == {"1":"VP" if ref == "CX27B" else "VA", "2":"GND"}
        if ref.startswith("K"):
            i = int(ref[1:])
            output = ["R1_TOP BIAS_ON", "ACIN AC_ON","PRE_LINP LINP","PRE_LINN LINN"][i-1]
            assert [nets[k] for k in "1234"] == [f"LED{i}", f"LED{i+1}" if i < 4 else "LED_RETURN", *output.split()]
            assert part["mpn"] == ("AQY212GS" if i < 3 else "AQY221N2SX")
        if src["tag"] in {"and","or","inv"}:
            assert nets["7"] == "GND" and nets["14"] == "V3"
            wanted = "2 4 6 8 10 12" if src["tag"] == "inv" else "3 6 8 11"
            assert src["outputs"] == wanted.split()
        if src["tag"] in {"monitor","TLV6700DDCR"}:
            assert [nets[k] for k in "12456"] == ["RUN","GND","GND","VA","NC"+ref[1:]]
        if src["tag"] == "supervisor":
            assert part["mpn"] == "TPS3808G33DBVR" and [nets[k] for k in "256"] == ["GND","V3","V3"]
            assert nets["4"] == ("CT" if ref in {"U13","U14","U24","U25"} else "NC")+ref[1:]
    assert [board["U11"]["pins"][str(i)] for i in range(1,15)] == (
        "MUTE_DRV SD_DRV VP REF SD_S PLAY_S REF REF F_S REF_RUN RUN_S GND GOOD_RUN GOOD_F".split())
    assert [board["U12"]["pins"][i] for i in "12345"] == "IN3 GND NC12E NC12X V3".split()
    assert mapping["U12"]["mpn"] == "TPS70933DBVR"


def csv_text(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def build():
    from native_lands import read_patterns
    mapping, board = package_map(), study()
    audit(mapping, board)
    stock = stock_records(mapping)
    data = read_patterns(mapping)
    data["files"] = {str(p.relative_to(BASE)): hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in OFFERS + [RC/"parts-two.csv", RC/"two-timer.json"]}
    pads = [dict(ref=ref, pin=pin, net=board[ref]["pins"][pin], pad=pad, mpn=item["mpn"],
                 code=item["code"], footprint=item["footprint"])
            for ref, item in sorted(mapping.items()) for pin, pad in item["pad"].items()]
    return {"lands.json": json.dumps(data, indent=2, sort_keys=True)+"\n",
            "pads.csv": csv_text(pads), "mainland.csv": csv_text([stock[m] for m in sorted(stock)])}


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to check every condition.")
    p = argparse.ArgumentParser()
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--write", action="store_true")
    modes.add_argument("--check", action="store_true")
    mode = p.parse_args()
    for name, text in build().items():
        dest = ARCHIVE / name
        if mode.write:
            dest.write_text(text)
        assert dest.read_text() == text, name
    print("Verified 217 positions, 621 pin assignments, 38 manufacturer numbers and 16 native footprints.")
