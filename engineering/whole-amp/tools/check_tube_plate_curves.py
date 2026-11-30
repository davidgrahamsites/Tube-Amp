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
    tube = instance.split()[0]
    plate, grid, current = (values(source, key) for key in ("Vp", "Vg", "Idata"))
    screen = values(source, "Vs") if tube == "6CA7" else [0] * len(plate)
    if len({len(column) for column in (plate, grid, screen, current)}) != 1:
        raise ValueError(f"Unequal vector lengths in {member}")
    chart = re.search(r"Source\s*=\s*'([^']+)'", source)[1]
    return simulate_points(chart, model_name, instance, zip(plate, grid, screen, current))


def simulate_points(chart, model_name, instance, points):
    model_path = SIM / "models" / model_name
    model = model_path.read_text().rstrip("\x1a\r\n ")
    model = model.replace("V=V(gs)^1.5", "V=URAMP(V(gs))^1.5")
    tube, pins = instance.split(" ", 1)
    rows = []
    for vp, vg, vs, target in points:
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
    return dict(chart=chart,
                model=model_name, model_sha256=hashlib.sha256(model_path.read_bytes()).hexdigest(),
                pins=pins, rms_error_mA=rms, points=rows)


def compare_sofia(directory):
    """Read isolated trace pixels at calibrated columns in the original GIFs."""
    from PIL import Image

    results = {}
    # At each chosen x the dotted grid contributes no pixels. Read high to low current.
    scans = [
        ("12ax7crv", "0b0bc8b324f8e77bd3accff9c445d27f5abbe46a268faa9f21efe3ba515584ff", 238, 450, 10, 0, -0.3, 6, "12AX7AMitch.m"),
        ("el34pent", "aa7d79d05b32a74eddfc560ced33a106ea0ff878b4ea39504673e365ed1aa8e7", 87, 750, 250, 200, -2, 11, "EL34.m"),
    ]
    for name, checksum, x, full_volts, full_mA, screen, grid_step, count, device in scans:
        path = directory / (name + ".gif")
        if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Unrecognized Audiomatica chart {name}")
        with Image.open(path) as image:
            gray = image.convert("L")
            ordinates = [y for y in range(5, 394) if gray.getpixel((x, y)) == 0]
        if len(ordinates) != (10 if name == "12ax7crv" else 11):
            raise ValueError(f"Unexpected number of traces at x={x}")
        vp = (x - 22) * full_volts / (508 - 22)
        amps_per_pixel = full_mA / (395 - 4) / 1000
        points = [(vp, round(i * grid_step, 1), screen, (395 - y) * amps_per_pixel)
                  for i, y in enumerate(ordinates[:count])]
        result = simulate_points(name, *DATASETS[device], points)
        result.update(url=f"https://www.audiomatica.com/tubes/img/{name}.gif",
                      gif_sha256=checksum, x_pixel=x, y_pixels=ordinates[:count],
                      origin_px=[22, 395], upper_right_px=[508, 4],
                      full_scale_V=full_volts, full_scale_mA=full_mA,
                      one_pixel_mA=full_mA/391, one_pixel_V=full_volts/486)
        results[name] = result
    path = SIM / "sofia-plate-curves.json"
    path.write_text(json.dumps(dict(results=results, limitation="Raster trace readout, unknown specimen spread; one screen setting, no screen-current data."),
                               indent=2, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help=f"Original curve archive from {SOURCE}")
    parser.add_argument("--sofia-curves", type=Path, help="Directory containing the original 12ax7crv.gif and el34pent.gif")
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
    if args.sofia_curves:
        compare_sofia(args.sofia_curves)
    for name, result in results.items():
        print(name, len(result["points"]), result["rms_error_mA"], max(result["points"], key=lambda row:abs(row["error_mA"])))


if __name__ == "__main__":
    main()
