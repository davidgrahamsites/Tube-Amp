"""Translate schematic positions and harness endpoints into physical demands. Do not edit CAD."""
from collections import Counter, defaultdict
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "evidence"
BOARDS = dict(main="Main", power="PowerControl", reverb="Reverb")
NEW = {("Main", "J3"): ("CL1130A", "Keep the SEND sleeve isolated.", "harness.html"),
       ("Main", "J4"): ("CL1160A", "Verify the RETURN normal contact.", "harness.html"),
       ("Main", "R151"): ("TR100FBE4R70", "Check the complete path at 4.465 to 4.935 ohms. Verify heat and its separate pair.", "feedback.html#heat"),
       ("PowerControl", "C221"): ("MKS2B041001C00JI00", "Check installed capacitance and hot surge voltage.", "one.html#dump"),
       ("PowerControl", "C240"): ("C0805C123J5GACTU", "Verify the LT3086 compensation network.", "one.html#dump"),
       ("PowerControl", "R234"): ("TR35FDE2R70", "Confirm the derived order code, mounting and pulse limit.", "one.html#dump")}
EXTERNAL = {"J3", "J4", "R151", "C151", "U3", "U4", "U6"}


def read(name):
    return json.loads((E/(name+".json")).read_text())


def demand(owner, ref, mpn, count, use, check, source, stage="study"):
    assert isinstance(count, int) and count > 0 and mpn and check
    return dict(owner=owner, ref=ref, mpn=mpn, count=count, use=use, check=check,
                source=source, stage=stage, approved=0)


def positions(terminals):
    old = read("positions")
    assert old["approved_quantity"] == 0
    legacy = {(p["board"], p["ref"]): p for p in old["positions"]}
    assert len(legacy) == len(old["positions"])
    rows, parts, extra = [], [], set()
    for file, board in BOARDS.items():
        for p in read(file+"-packages")["parts"]:
            ref = p["ref"]
            key = (board, ref)
            legacy_part = legacy.pop(key, {})
            prior = legacy_part.get("trial", "")
            number = p["mpn"]
            msg = p["hold"] or legacy_part.get("check", "")
            origin = "B drawing" if number else "T08 trial"
            src = "evidence/"+file+"-packages.json" if number else "evidence/positions.json"
            if ref.startswith("H"):
                group = "mount"
                msg = "Count support hardware in the mechanical check."
            elif ref == "NT630":
                group = "net tie"
                msg = "No separate component. Preserve the single connection."
            elif ref in ("JM031", "JM044"):
                assert p["pins"] == {"1":"CLEAN_OUT"}
                group = "internal"
                msg = "No external connection."
            elif ref.startswith(("JM", "JP", "JC", "JR")):
                group = "interface"
                endpoint, header = terminals.pop(ref)
                if number:
                    assert number == header, (ref, number, header)
                msg = "Count once in "+endpoint+". Check all numbered contacts."
            else:
                group = "part"
                if not number:
                    if prior:
                        number = prior
                    else:
                        number, msg, src = NEW[key]
                        origin = "T16 trial"
                        extra.add(key)
                if prior:
                    assert prior == number, (ref, prior, number)
                msg = msg or "Check maker, value, rating, package and fit before use."
                if ref in EXTERNAL:
                    msg = "Keep the panel or separate support. "+msg
                if key==("PowerControl","Q202"):
                    assert number=="2N7002P" and p["package"].endswith(":SOT-23")
                    number="2N7002P,215"
                    src="evidence/one-sources.json"
                    msg="Nexperia packing trial. Preserve STOP_GATE, BRK_RTN and BRK_SHDN in pin order. Verify the pinout."
                if key==("PowerControl","D343"):
                    msg="Use the Littelfuse unidirectional trial only. Verify the clamp and failure energy."
                parts.append(demand(board, ref, number, 1, p["value"], msg, src))
            rows.append(dict(board=board, ref=ref, value=p["value"], category=group,
                             proposed_part=number if group=="part" else "",
                             origin=origin if group=="part" else "", package=p["package"],
                             check=msg, approved=0))
    assert extra == set(NEW) and not terminals
    assert len(rows) == len({(q["board"], q["ref"]) for q in rows}) == 484
    assert Counter(q["category"] for q in rows) == {
        "part":377, "interface":90, "internal":2, "mount":14, "net tie":1}
    assert Counter(q["owner"] for q in parts) == {"Main":113, "PowerControl":181, "Reverb":83}
    assert len(legacy) == 26
    return rows, parts, [dict(board=b, ref=r, former=p.get("trial",""), approved=0)
                         for (b, r), p in sorted(legacy.items())]


def cable_ends():
    wires = read("wire-map")
    assert not wires["assembly_released"]
    terminals, ends, parts = {}, [], []
    for name, record in wires["interfaces"].items():
        kind = record["type"]
        n, header, mate, terminal, limits, wire, links = wires["families"][kind]
        header, mate = header.removesuffix(" study"), mate.removesuffix(" study")
        assert len(record["labels"]) == len(record["contacts"]) == n
        used = sum(c!="-" for c in record["contacts"])
        for pin, net in zip(record["labels"], record["contacts"]):
            if pin.startswith("J"):
                ref = pin.split(".")[0]
                assert terminals.setdefault(ref, (name, header)) == (name, header)
            elif pin == "":
                assert net == "-"
            else:
                assert pin == "Additional branch" and net != "-"
        ends.append(dict(end=name, family=kind, slots=n, used=used, empty=n-used,
                         header=header, mate=mate, terminal=terminal,
                         crimp_count=used if terminal!="Screw" else 0,
                         original_refs=" ".join(record["labels"]), wire=wire, approved=0))
        args = ("evidence/wire-map.json",)
        parts.append(demand("Headers", name, header, 1, kind+" header", limits, *args))
        parts.append(demand("Mates", name, mate, 1, kind+" mating plug", wire, *args))
        if terminal != "Screw":
            parts.append(demand("Contacts", name, terminal, used, kind+" crimp", wire, *args))
    assert len(ends) == 56 and sum(e["slots"] for e in ends) == 180
    assert sum(e["empty"] for e in ends) == 20
    assert set(x["end"] for x in ends if "J" not in x["original_refs"]) == {"RV3","RV7"}
    return parts, ends, terminals


def panel():
    panel = read("panel-ends")
    grouped = defaultdict(list)
    results = []
    for x in panel["contacts"]:
        grouped[x["control"]].append(x)
    assert set(grouped) == {"RV"+str(i) for i in range(1,10)} | {"RV602"}
    src = "evidence/panel-ends.json"
    for key, contacts in grouped.items():
        assert len(contacts)==3 and len({c["part"] for c in contacts}) == 1
        results.append(demand("Controls", key, contacts[0]["part"], 1,
                              contacts[0]["function"], "Check the shaft, taper and all three lugs.", src))
    reader = panel["external_reader"]
    assert not reader["release"]
    for item, count in [("header",1), ("housing",1), ("contact",3)]:
        results.append(demand("Controls", "Wet "+item, reader[item], count,
                              "Separate reader", "Check return, wiper and 5 V order.", src))
    assert len(results) == 13
    return results
