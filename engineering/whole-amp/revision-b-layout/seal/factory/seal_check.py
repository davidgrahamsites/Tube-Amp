"""Reproduce the two-board, two-face capacitor seal check. No CAD or thermal writes."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from seal_inputs import HERE,OUT,BOARDS,PART,CENTERS,SOURCE,version,private,stamp,read,sha
from seal_copper import evaluate,basics
from seal_diagram import face,inner


def audit():
    start = stamp()
    boards,records = {},{}
    for label,path in BOARDS.items():
        print("seal_check.py  /  KiCad and copper",label,flush=True)
        with private(label) as (board,native):
            result = evaluate(board,native)
            result["pcb_hash"] = sha(path)
            boards[label],records[label] = board,result
    first,last = records["B1"],records["review"]
    assert first["track_count"]==1003 and last["track_count"]==1017
    assert first["native"]["parts"]==last["native"]["parts"]
    for ref in CENTERS:
        a,b = [r["capacitors"][ref] for r in (first,last)]
        assert a["native_contours"]==b["native_contours"]
        assert a["gaps_from_case_edge"]["other_surface_pad"]==b["gaps_from_case_edge"]["other_surface_pad"]
        for record in (a,b):
            assert record["gaps_from_case_edge"]["different_surface_net"]["id"]=="D510.2"
            assert record["slot_nearest_foil"]["gap_mm"]>=1.
            assert record["slot_nearest_raw"]["gap_mm"]>=1.14
            assert record["gaps_from_case_edge"]["via"]["gap_mm"]>30
            assert record["gaps_from_case_edge"]["external_track"]["gap_mm"]>8
            assert record["gaps_from_case_edge"]["external_fill"] is None
    assert face(boards["B1"])==face(boards["review"])
    drawings = {"openings.svg":face(boards["review"]),"buried.svg":inner(boards["B1"],boards["review"])}
    assert start==stamp()
    scripts = {f.name:sha(f) for f in sorted(HERE.glob("seal_*.py"))}
    return dict(sources=start,code=scripts,reader=version(),manufacturer=SOURCE,mpn=PART,
        common=basics(),layouts=records,
        geometry_notes=["Case circles use maximum diameter at nominal centers, with no added shift.",
            "Mask and face polygon counts come directly from KiCad. Polygons approximate curved edges.",
            "The exposed land calculation subtracts each drill. It excludes barrel and solder surfaces.",
            "Layer areas exclude both terminal lands. Net areas count each overlap once.",
            "A foreign net here means any net except B_RAW and GND. Other components are listed separately.",
            "The flat surface lower bound ignores the inside of the slot, hardware, debris and leaked fluid."],
        figures={k:sha256(v.encode()).hexdigest() for k,v in drawings.items()},
        correction_applied=False,hardware_verified=False,manufacturer_approval=False,release=False),drawings


def main():
    parser = ArgumentParser()
    parser.add_argument("--record",action="store_true")
    args = parser.parse_args()
    data,figures = audit()
    path = OUT/"audit.json"
    if args.record:
        for name,content in figures.items():
            (OUT/name).write_text(content)
        path.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
    assert read(path)==data
    assert all(sha(OUT/name)==digest for name,digest in data["figures"].items())
    print("Checked all four case positions, eight outer faces and all internal foil.")


if __name__=="__main__":
    main()

