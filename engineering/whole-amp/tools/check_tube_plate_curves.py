"""Check installed subcircuits at Koren's published plate-curve coordinates."""
import argparse
import hashlib
import json
import math
import re
from pathlib import Path
from zipfile import ZipFile

import spice_runtime as spice

SIM = Path(__file__).resolve().parents[1] / "simulation"
SOURCE = "https://www.normankoren.com/Audio/Tuparam.zip"
DATASETS = {
    "12AX7ASYL.m": ("dm12ax7s.inc", "12AX7A a g 0"),
    "12AX7AMitch.m": ("dm12ax7s.inc", "12AX7A a g 0"),
    "EL34.m": ("6ca7s.inc", "6CA7 a s g 0"),
}


def values(source, name):
    match = re.search(r"^" + name + r"\s*=\s*\[([^\]]+)\]", source, re.M)
    if not match:
        raise ValueError(f"Missing point vector {name}")
    return [float(v) for v in match[1].split()]


def compare(archive, member, model_name, instance):
    source = archive.read(member).decode("ascii").replace("\r", "\n")
    model_path = SIM / "models" / model_name
    model = model_path.read_text().rstrip("\x1a\r\n ")
    model = model.replace("V=V(gs)^1.5", "V=URAMP(V(gs))^1.5")
    tube, pins = instance.split(" ", 1)
    plate, grid, current = (values(source, key) for key in ("Vp", "Vg", "Idata"))
    screen = values(source, "Vs") if tube == "6CA7" else [0] * len(plate)
    if len({len(column) for column in (plate, grid, screen, current)}) != 1:
        raise ValueError(f"Unequal vector lengths in {member}")
    rows = []
    for vp, vg, vs, target in zip(plate, grid, screen, current):
        deck = f"DC plate curve\n{model}\nVp a 0 {vp}\nVg g 0 {vg}\nVs s 0 {vs}\nX1 {pins} {tube}\n.op\n.end"
        spice.load(deck)
        spice.cmd("op")
        actual = -spice.vector("vp#branch")[0] * 1000
        if not math.isfinite(actual):
            raise ArithmeticError(deck)
        rows.append(dict(plate_V=vp, grid_V=vg, screen_V=vs if tube=="6CA7" else None,
                         chart_mA=target*1000, model_mA=actual, error_mA=actual-target*1000))
        spice.cmd("destroy all")
    rms = math.sqrt(sum(row["error_mA"]**2 for row in rows)/len(rows))
    return dict(chart=re.search(r"Source\s*=\s*'([^']+)'", source)[1],
                model=model_name, model_sha256=hashlib.sha256(model_path.read_bytes()).hexdigest(),
                pins=pins, rms_error_mA=rms, points=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help=f"Original curve archive from {SOURCE}")
    args = parser.parse_args()
    digest = hashlib.sha256(args.archive.read_bytes()).hexdigest()
    if digest != "10007627355246675a73afcaa08a704ff6b026a980f7f14cdd0449a1954beed9":
        raise ValueError("Curve archive checksum differs from the reviewed edition")
    with ZipFile(args.archive) as archive:
        results = {name: compare(archive, name, *device) for name, device in DATASETS.items()}
    report = dict(source=SOURCE, sha256=digest, current="into plate", results=results,
                  limitation="Typical digitized points from different publications. No specimen, screen-current, dynamic or fault validation.")
    path = SIM / "tube-plate-curves.json"
    path.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    for name, result in results.items():
        print(name, len(result["points"]), result["rms_error_mA"], max(result["points"], key=lambda row:abs(row["error_mA"])))


if __name__ == "__main__":
    main()
