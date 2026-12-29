"""T05-C keeps the B circuit and four component centers. Fit the maker's PTFR copper."""
from pathlib import Path
import json
import sys
from unittest.mock import patch
HERE = Path(__file__).resolve().parent
D = HERE.parent
B = D/"revision-b"
sys.path.insert(0,str(B))
import population as prior
from population import read,base

REFERENCES = ("R3","R4","R6","R15")
LAND = "R_0603_RESI_PTFR"
URL = "https://atta.szlcsc.com/upload/public/pdf/source/20250401/FF0B2EF5B31106388F28E532ECCD4B84.pdf#page=3"


def target():
    parts = prior.contract()
    reference = prior.check(parts)
    assert reference == read(B/"evidence/intent.json")
    assert {r for r,d in parts.items() if d.get("fields",{}).get("Trial part","").startswith("PTFR0603")} == set(REFERENCES)
    for ref in REFERENCES:
        row = parts[ref]
        assert row["footprint"] == base.RSM
        row["footprint"] = base.LIB+":"+LAND
        row["datasheet"] = URL
    expected = base.native_map(parts)
    assert len(expected) == 61
    for k,row in expected.items():
        assert dict(row,footprint=reference[k]["footprint"]) == reference[k]
    return parts


def footprint():
    import package
    span,width,gap = 3.00,1.20,1.00
    length = (span-gap)/2
    center = (span+gap)/4
    pads = [f'"{k}" smd rect (at {sign*center} 0)(size {length} {width})(layers "F.Cu" "F.Mask" "F.Paste")'
            for k,sign in [(1,-1),(2,1)]]
    return package.make(LAND, "RESI PTFR0603. PTFR-C16003-V8, page 3. Recommended a 3.00, b 1.20, c 1.00 mm. "+URL,
                        pads,(1.60,.80),(span/2+.25,width/2+.25),[],"smd")


def draw(home):
    import draw_b
    import seal_b
    seal_b.validate()
    assert D.parents[2] not in home.parents and home.name == "carrier-c"
    assert not list(home.glob("*.kicad_pcb"))
    rows = target()
    (home/"intent.json").write_text(json.dumps(base.native_map(rows),ensure_ascii=False,indent=1)+"\n")
    def cover(sheet):
        draw_b.COVER(sheet)
        sheet.text(16,146,"T05-C    RESI pads at R3, R4, R6 and R15. Retain the T05-B circuit. Check both control limits.")
    def title(self,paper="A4"):
        text = draw_b.CONTENTS(self,paper)
        assert '(rev "T05-A")' in text
        return text.replace('(rev "T05-A")','(rev "T05-C")')
    with (patch.object(draw_b,"cover",cover),patch.object(draw_b,"title",title),
          patch.object(draw_b,"contract",target),patch.object(draw_b,"check",base.native_map)):
        draw_b.run(home)
    pretty = home/(base.LIB+".pretty")
    (pretty/(LAND+".kicad_mod")).write_text(footprint())
    with (pretty/"CONTEXT.md").open("a") as f:
        f.write("\n## RESI PTFR0603\n\nCompare the four PTFR parts with [the maker drawing]("+URL+"). Check the 3.00 mm span, 1.20 mm width and 1.00 mm gap. All dimensions apply to the copper.\n")
    assert len(list(home.glob("*.kicad_sch"))) == 5
    print("lands_c.py", len(rows), "references. New footprint", LAND)


if __name__=="__main__":
    assert __debug__
    draw(Path(sys.argv[1]).resolve())
