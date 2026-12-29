"""Stage an isolated B1 project. Only the scratch copy may change."""
from pathlib import Path
import re
import shutil
import sys

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "evidence"
B1 = HERE.parents[1]
sys.path.insert(0, str(B1 / "capture"))
from paths import read, sha, pcb, E, footprint, KICAD, SUITE

SOURCE = pcb("power")
SHEET = "01_rectifier.kicad_sch"
PLAN = HERE / "layout.json"
BASE_LAND = "Renegade_Selected:Vishay_BY255P_DO201AD_P30.48"
ALTERNATE = "Renegade_B1:D_BY255P_DO201AD_P20.32_trial"
LAND = Path("library/Renegade_B1.pretty") / (ALTERNATE.split(":")[1] + ".kicad_mod")
KPY = SUITE / "Frameworks/Python.framework/Versions/Current/bin/python3"
CACHE = Path.home() / "Library/Caches/RenegadeEngineering/current"


def inputs():
    files = [p for p in SOURCE.parent.iterdir() if p.suffix in
             (".kicad_pro", ".kicad_pcb", ".kicad_sch", ".kicad_dru") or p.name.endswith("-lib-table")]
    files.extend([footprint(BASE_LAND), E / "power-routing.json", E / "power-source.json",
                  E / "power-geometry.json", E / "power-native.json", E / "power-audit.json", E / "fit.json",
                  B1 / "fit/trial.json", B1 / "placement/datum.json", PLAN])
    names = {p.name: sha(p) for p in sorted(files)}
    assert len(names) == len(files)
    return names


def source_checks():
    plan = read(PLAN)
    identities = inputs()
    for field, path in (("base", SOURCE), ("project", SOURCE.with_suffix(".kicad_pro")),
                        ("rules", SOURCE.with_suffix(".kicad_dru")), ("routing", E / "power-routing.json")):
        assert plan[field] == identities[path.name], path
    source = read(E / "power-source.json")
    assert all(identities[k] == v for k, v in source["inputs"].items())
    assert all(sha(footprint(name)) == v for name,v in source["packages"].items())
    assert not read(SOURCE.with_suffix(".kicad_pro"))["board"]["design_settings"]["drc_exclusions"]
    assert not (SOURCE.parent.parent / LAND).exists()
    return identities


def stage(root):
    """Retain intact native tables in B1. Only redirect links in the disposable copy."""
    assert root.resolve().is_relative_to(CACHE.resolve()) and not root.is_symlink()
    base = SOURCE.parent
    target = root / "power"
    target.mkdir(exist_ok=False)
    local = root / LAND.parent
    local.mkdir(parents=True)
    for path in (base.parent / LAND.parent).glob("*.kicad_mod"):
        shutil.copyfile(path, local / path.name)
    for path in base.iterdir():
        if path.suffix in (".kicad_pro", ".kicad_sch", ".kicad_dru", ".kicad_pcb"):
            shutil.copyfile(path, target / path.name)
        if path.name in ("sym-lib-table", "fp-lib-table"):
            txt = path.read_text().replace("${KIPRJMOD}", str(base))
            txt = txt.replace(str(base) + "/../library/Renegade_B1.pretty", str(local))
            (target / path.name).write_text(txt)
    return target / SOURCE.name


def reform(text):
    """Shorten both free lead spans by 5.08 mm. Preserve body, band, pads and hole diameters."""
    assert read(PLAN)["diode_pitch_mm"] == 20.32
    text = text.replace(BASE_LAND, ALTERNATE).replace(BASE_LAND.split(":")[1], ALTERNATE.split(":")[1])
    text = text.replace("formed pitch30.48mm", "trial pitch 20.32 mm")
    def shift(m):
        value = float(m.group(2))
        if value < 10: return m[0]
        assert round(value, 2) in {10.49, 11.49, 15.24, 19.99, 28.88, 30.48, 32.28}, value
        return m.group(1) + str(round(value - (5.08 if value < 25 else 10.16), 2))
    return re.sub(r"(\((?:at|start|end) )(-?[\d.]+)(?= )", shift, text)


def set_footprints(root):
    source = root / "power" / SHEET
    text = source.read_text()
    field = '(property "Footprint" "' + BASE_LAND + '"'
    assert text.count(field) == 4
    source.write_text(text.replace(field, field.replace(BASE_LAND, ALTERNATE)))
    (root / LAND).write_text(reform(footprint(BASE_LAND).read_text()))
    path = root / "power" / SOURCE.name
    board = path.read_text()
    for ref in ("D3", "D4", "D5", "D6"):
        i = board.index('(property "Reference" "' + ref + '"')
        lo = board.rindex('\n\t(footprint ', 0, i)
        hi = board.index('\n\t(footprint ', i)
        block = board[lo:hi]
        assert block.count(BASE_LAND) == 1
        first = block.index('(descr ')
        update = block[:first].replace(BASE_LAND, ALTERNATE) + reform(block[first:])
        assert update.count('(at 20.32 0)') == 1
        board = board[:lo] + update + board[hi:]
    path.write_text(board)


def trim(root):
    """Remove declared trace IDs on the scratch file before loading KiCad."""
    path = root / "power" / SOURCE.name
    board = path.read_text()
    plan = read(PLAN)
    routing = read(E / "power-routing.json")
    from collections import Counter
    def key(values):
        return tuple(values[:2] + [round(z, 5) for z in values[2:]])
    removed = Counter(key(routing["tracks"][i]) for i in plan["remove_track_indices"])
    layers = read(E / "power-geometry.json")["layers"]
    def keep(match):
        fragment = match[0]
        name = re.search(r'\(net "([^"]+)"\)', fragment)[1]
        layer = layers.index(re.search(r'\(layer "([^"]+)"\)', fragment)[1])
        coords = [float(x) for f in ("start", "end", "width") for x in
                  re.search(r"\(" + f + r" ([^)]*)\)", fragment)[1].split()]
        requested = key([name, layer] + coords)
        if removed[requested]:
            removed[requested] -= 1
            return ""
        return fragment
    board, count = re.subn(r"\n\t\(segment\b.*?\n\t\)", keep, board, flags=re.S)
    assert count == len(routing["tracks"]) and not +removed
    board, labels = re.subn(r"\n\t\(gr_text\b.*?\n\t\)", "", board, flags=re.S)
    assert labels == 28
    path.write_text(board)
