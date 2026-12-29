"""Read the saved Main candidate and verify the four Drive resistor model inputs."""
import argparse
from hashlib import sha256
from html.parser import HTMLParser
import json
from math import isclose, pi, sqrt
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
PAIRS = {"R21": ("R146", "B_PRE", "DR_P3"), "R22": ("R145", "DR_CF", "GND")}
REFS = [r for a, (b, *_) in PAIRS.items() for r in (a, b)]
BOARD = "wide-review/main/Main_B.kicad_pcb"
SCHEMATIC = "wide-review/main/05_drive.kicad_sch"
MODEL = ["heat/axial.py", "heat/gap_model.py", "heat/review_heat.py", "evidence/main-wide-geometry.json"]


def verify(ok, label):
    if not ok:
        raise ValueError(label)


def near(a, b):
    verify(isclose(a, b, rel_tol=1e-8, abs_tol=1e-10), (a, b))


class Inputs:
    def __init__(self):
        self.hashes = {}

    def read(self, name):
        data = (BASE / name).read_bytes()
        self.hashes[name] = sha256(data).hexdigest()
        return json.loads(data) if name.endswith(".json") else data.decode()


def design(src, spec):
    sch = src.read(SCHEMATIC)
    pcb = src.read(BOARD)
    geo = src.read(MODEL[-1])
    patch = src.read("evidence/drive-pairs-check.json")
    review = src.read("evidence/wide-review.json")
    verify(geo["pcb_hash"] == review["board_hash"] == src.hashes[BOARD], "Main board mismatch")
    verify(set(patch["parts"]) == set(REFS), "Pair coverage")
    near(spec["resistance_ohm"], patch["each_ohm"])
    near(spec["resistance_ohm"] / 2, patch["equivalent_ohm"])
    name = "Renegade_Selected:Yageo_FMP200_L9.0_D3.9_P15.24"
    for ref in REFS:
        label = f'(property "Reference" "{ref}"'
        blocks = [p for p in pcb.split('\n\t(footprint ')[1:] if label in p]
        lines = [p for p in sch.splitlines() if label in p]
        verify(len(lines) == len(blocks) == 1 and blocks[0].startswith(f'"{name}"'), ref)
        verify(name in lines[0] and all('(property "Value" "200k"' in p for p in (lines[0], blocks[0])), ref)
    parts = geo["parts"]
    length, dl = spec["length_mm"]
    diameter, dd = spec["diameter_mm"]
    d, delta = spec["wire_mm"]
    xy, gaps = {}, {}
    for a, (b, n1, n2) in PAIRS.items():
        for key in (a, b):
            pads = parts[key]["pads"]
            verify([p[:2] for p in pads] == [["1", n1], ["2", n2]], key)
            for p in pads:
                verify(p[4:6] == [1.8, 1.8] and p[7:9] == [.9, .9], key)
            xy[key] = [p[2:4] for p in pads]
            near(pads[0][3], pads[1][3])
            near(pads[0][2] - pads[1][2], 15.24)
        for x, y in zip(xy[a], xy[b]):
            near(x[0], y[0])
        centers = xy[b][0][1] - xy[a][0][1]
        gaps[a] = [centers - diameter, centers - diameter - dd]
    centers = xy["R22"][0][1] - parts["C141"]["origin"][1]
    gaps["C141"] = [centers - (diameter + 13.) / 2, centers - (diameter + dd + 13.2) / 2]
    return dict(main_sha256=geo["pcb_hash"], pad_centers_mm=xy, pitch_mm=15.24, drill_mm=.9,
                land_mm=1.8, radial_nominal_hole_max_wire_mm=(.9 - d - delta) / 2,
                bend_space_mm=(15.24 - length - dl) / 2, nominal_close_gap_mm=gaps)


def loads(src, spec):
    r, tol = spec["resistance_ohm"], spec["tolerance"]
    lo, hi = r * (1 - tol), r * (1 + tol)
    rows = []
    for line in (220, 242):
        data = src.read(f"evidence/loss-drive-{line}-64.json")
        window = data["windows"][-1]
        near(data["line_V"], line)
        near(window["end_s"], .9)
        near(window["span_s"], .1)
        for a, (b, n1, n2) in PAIRS.items():
            branch = window["cards"][a]
            verify(branch["nodes"] == [n1.lower(), "0" if n2 == "GND" else n2.lower()], a)
            near(float(branch["value"]), r / 2)
            v = branch["rms_V"]
            near(branch["mean_W"], 2 * v**2 / r)
            rows.append(dict(line_V=line, drive_mVpk=data["drive_mVpk"], refs=[a, b], rms_V=v,
                             peak_V=branch["peak_A"] * r / 2, rms_mA_each=v * 1000 / r,
                             power_W_each=v**2 / r, at_lo_W=v**2 / lo, at_hi_W=v**2 / hi))
    p, upper = spec["watts_at_70C"], spec["range_C"][1]
    p140 = p * (upper - 140) / (upper - 70)
    worst = max(x["at_lo_W"] for x in rows)
    return dict(windows=rows, pair_range_ohm=[lo / 2, hi / 2], opposite_ohm=lo * hi / (lo + hi),
                lower_R_share=hi / (hi + lo), worst_70C_fraction=worst / p,
                ceiling_70C_V=min(spec["work_V"], sqrt(p * lo)), at_140C_W=p140,
                at_140C_low_R_limit_V=min(spec["work_V"], sqrt(p140 * lo)))


def per_lead(k, d, length, series=0.):
    return 1000 / (length * 1000 / (pi * (d / 2)**2 * k) + series)


def conductance(src, specs, geo):
    for name in MODEL[:-1]:
        src.read(name)
    spec = specs["yageo"]
    l, dl = spec["length_mm"]
    od, do = spec["diameter_mm"]
    d, dd = spec["wire_mm"]
    length = (geo["pitch_mm"] - l + od) / 2 + 1
    half_span = (dl + do) / 2
    k_cu = specs["copper"]["bulk_W_mK"]
    trials = [(15, d-dd, 0), (50, d-dd, 0), (50, d, 0), (50, d+dd, 0),
              (350, d, 0), (350, d, 300), (k_cu, d, 0)]
    values = [dict(k_W_mK=k, d_mm=d0, series_K_W=extra,
                   per_wire_mW_K=per_lead(k, d0, length, extra)) for k, d0, extra in trials]
    return dict(lift_mm=1, length_mm=length, length_range_mm=[length-half_span, length+half_span],
                pure_geometry_50_mW_K=[per_lead(50, d-dd, length+half_span),
                                       per_lead(50, d+dd, length-half_span)], sensitivities=values)


def saved_heat(src, geo, losses, wires):
    rows = []
    for idx, line in [(325, 220), (453, 242)]:
        power = {r: v["power_W_each"] for v in losses["windows"] if v["line_V"] == line for r in v["refs"]}
        for mode in ("target", "shielded"):
            for state in (("nominal", "close", "thin") if line == 220 else ("nominal",)):
                path = f"evidence/review-wide-{mode}-1-{idx}-drive-64-{state}.json"
                data = src.read(path)
                verify(data["boards"]["main"] == geo["main_sha256"], path)
                verify(data["mode"] == mode and data["state"] == state and data["step_mm"] == 1, path)
                verify(data["circuit"]["line_V"] == line and data["circuit"]["index"] == idx, path)
                for name in MODEL + [f"evidence/loss-drive-{line}-64.json"]:
                    verify(data["inputs"]["revision-b-layout/" + name] == src.hashes[name], name)
                result = data["result"]
                near(result["condition"]["air"], 70)
                k, d = (15, .50) if state == "thin" else (50, .55)
                case = result["lead_case"]
                near(case["lead_W_mK"], k)
                near(.55 * case["lead_diameter_factor"], d)
                near(case["lift_mm"], wires["lift_mm"])
                for link in result["links"]:
                    key = "C141" if link["second"] == "C141" else link["first"]
                    near(link["gap_mm"], geo["nominal_close_gap_mm"][key][state != "nominal"])
                temps = {}
                for ref in REFS:
                    unit = result["devices"][ref]
                    near(unit["power_W"], power[ref])
                    near(unit["power_W"], sum(unit["to_board_W"]) + unit["to_air_W"] + unit["to_neighbors_W"])
                    temps[ref] = unit["body_C"]
                    for j in (0, 1):
                        g = per_lead(k, d, wires["length_mm"]) / 1000
                        near(unit["conductance_W_K"][j], g)
                        near(unit["to_board_W"][j], g * (temps[ref] - unit["board_ports_C"][j]))
                cap = result["capacitor"]
                near(cap["probe_C"], result["land_C"]["C141"]["peak_C"] +
                     cap["Rth_K_W"] * (cap["received_W"] + cap["ripple_W"]))
                rows.append(dict(source=path, line_V=line, mode=mode, state=state, body_C=temps,
                                 C141_proxy_C=cap["probe_C"], C141_received_mW=1000 * cap["received_W"]))
    return rows


def calculate():
    src = Inputs()
    specs = src.read("drive-parts/sources.json")
    failed = src.read("drive-parts/catalog.json")["observation"]
    verify(failed["query"] == specs["mpn"] and failed["http"] == "302" and not failed["bytes"], "Catalog")
    geo = design(src, specs["yageo"])
    loss = loads(src, specs["yageo"])
    leads = conductance(src, specs, geo)
    rows = saved_heat(src, geo, loss, leads)
    return dict(mpn=specs["mpn"], references=REFS, geometry=geo, loss=loss, leads=leads, saved_heat=rows,
                inputs_sha256=src.hashes, hardware_verified=False, supplier_approved=False, release=False)


class Report(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = {}
        self.links, self.ids = set(), set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "table":
            self.table = self.tables.setdefault(attrs.get("id"), [])
        if tag == "tr":
            self.row = []
        if "href" in attrs or "src" in attrs:
            self.links.add(attrs.get("href", attrs.get("src")))

    def handle_data(self, data):
        self.value = data.strip()

    def handle_endtag(self, tag):
        if tag == "td":
            self.row.append(self.value)
        if tag == "tr" and self.row:
            self.table.append(self.row)


def report_check(data):
    doc = Report()
    doc.feed((HERE / "index.html").read_text())
    for url in doc.links:
        if url.startswith("#"):
            verify(url[1:] in doc.ids, url)
        elif not url.startswith("https://"):
            verify((HERE / url.split("#")[0]).is_file(), url)
    loss = [[str(v["line_V"]), " / ".join(v["refs"]), f'{v["rms_V"]:.2f}', f'{v["peak_V"]:.2f}',
             f'{v["power_W_each"]:.5f}', f'{v["at_lo_W"]:.5f}'] for v in data["loss"]["windows"]]
    heat = [[str(v["line_V"]), v["mode"], v["state"], *[f'{v["body_C"][r]:.2f}' for r in REFS],
             f'{v["C141_proxy_C"]:.2f}'] for v in data["saved_heat"]]
    wire = [[f'{v["d_mm"]:.2f}', f'{v["k_W_mK"]:g}', str(v["series_K_W"]),
             f'{v["per_wire_mW_K"]:.3f}'] for v in data["leads"]["sensitivities"]]
    for key, values in (("loss-table", loss), ("heat-table", heat), ("wire-table", wire)):
        verify(doc.tables[key] == values, (key, values))
    print(f"Verified {len(loss)} load rows, {len(wire)} lead cases, {len(heat)} saved maps and local links.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = calculate()
    target = HERE / "evidence.json"
    output = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if args.check:
        verify(target.read_text() == output, "Review stale evidence")
        report_check(result)
    else:
        target.write_text(output)
        print("Saved", target.name)
