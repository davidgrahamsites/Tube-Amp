"""Read four filter and three rectifier bodies on the frozen PowerControl board."""
import hashlib
import json
import math
import sys
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1]
ROOT = MODULE.parents[2]
sys.path.insert(0, str(ROOT / "engineering/whole-amp/tools"))
from native_sexpr import children, field, fps, parse

BOARD = ROOT / "engineering/whole-amp/three-board-layout/boards/Renegade_PowerControl.kicad_pcb"
CONTRACT = MODULE / "panasonic-contract.json"
SHEET = MODULE / "evidence/Panasonic-EZPV-R9.pdf"
CAPS = ("C12", "C13", "C25", "C26")
DIODES = ("D3", "D4", "D5")
OUTPUT = MODULE / "results"


def position(footprint, point):
    x, y, angle = map(float, field(footprint, "at")[1:])
    a, b = map(float, point[1:3])
    angle = math.radians(angle)
    return [round(x + a * math.cos(angle) + b * math.sin(angle), 4),
            round(y - a * math.sin(angle) + b * math.cos(angle), 4)]


def body(footprint):
    rect, = [r for r in children(footprint, "fp_rect") if field(r, "layer")[1] == '"F.Fab"']
    a, b = [position(footprint, field(rect, name)) for name in ("start", "end")]
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]


def gap(a, b):
    return round(math.hypot(max(0, a[0]-b[2], b[0]-a[2]), max(0, a[1]-b[3], b[1]-a[3])), 4)


def examine():
    native = parse(BOARD.read_text())
    footprints = fps(native)
    component = json.loads(CONTRACT.read_text())
    bodies = {ref: body(footprints[ref]) for ref in CAPS + DIODES}
    spacing = component["recommended_neighbor_spacing_mm"]
    maximum_length, maximum_width, _ = (nominal + tolerance for nominal, tolerance in
        zip(component["body_nominal_L_W_H_mm"], component["body_tolerance_plus_minus_mm"]))
    positions = {}
    for ref, rail in zip(CAPS, ("B_EARLY", "B_PRE", "B_PRE", "B_SCREEN")):
        fp = footprints[ref]
        pads = [{"pin": p[1].strip('"'), "net": field(p, "net")[1].strip('"'), "xy_mm": position(fp, field(p, "at")),
                 "hole_mm": float(field(p, "drill")[1]), "copper_mm": list(map(float, field(p, "size")[1:]))}
                for p in children(fp, "pad")]
        assert [(p["pin"],p["net"]) for p in pads] == [("1",rail)]*2 + [("2","GND")]*2
        assert all(p["hole_mm"] == 1.8 and p["copper_mm"] == [4,4] for p in pads)
        width, length = (round(bodies[ref][i+2]-bodies[ref][i], 3) for i in (0,1))
        assert (width, length) == (maximum_width, maximum_length)
        closest = min(DIODES, key=lambda d: gap(bodies[ref], bodies[d]))
        clearance = gap(bodies[ref], bodies[closest])
        assert bodies[ref][1] < bodies[closest][3] and bodies[closest][1] < bodies[ref][3]
        positions[ref] = {"pads":pads, "center_xy_mm":[round((bodies[ref][i]+bodies[ref][i+2])/2, 3) for i in (0,1)],
                          "nearest_among_three_rectifiers":closest, "physical_case_gap_mm":clearance,
                          "max_centered_width_from_this_rectifier_only_mm":round(width + 2*(clearance-spacing), 3)}
    pitch = component["pitch_nominal_mm"]
    actual = positions["C12"]["pads"]
    pitch_native = [math.dist(actual[0]["xy_mm"], actual[i]["xy_mm"]) for i in (2,1)]
    assert all(math.isclose(a,b) for a,b in zip(pitch_native,pitch))
    pitch_high = [x+t for x,t in zip(pitch,component["pitch_tolerance_plus_minus_mm"])]
    d_max = component["lead_nominal_diameter_mm"] + component["lead_diameter_tolerance_plus_minus_mm"]
    shortfall = math.hypot(*pitch_high) - (math.hypot(*pitch_native) + actual[0]["hole_mm"] - d_max)
    plate = float(field(field(native,"general"),"thickness")[1])
    return {"checkpoint":"CB-509","part":component["mpn"],
            "inputs_sha256":{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (BOARD,CONTRACT,SHEET)},
            "manufacturer_drawing":component["source_url"], "recommended_neighbor_spacing_mm":spacing,
            "scope":"Physical cases centered in the frozen top-side footprints. Diode cases exclude leads and drawing stroke. The three diode comparisons do not exhaust all neighbors.",
            "bodies_xyxy_mm":bodies,"positions":positions,
            "capacitor_case_gaps_left_to_right_mm":[gap(bodies[a],bodies[b]) for a,b in zip(CAPS,CAPS[1:])],
            "centers_left_to_right_distances_mm":[round(math.dist(positions[a]["center_xy_mm"],positions[b]["center_xy_mm"]),4) for a,b in zip(CAPS,CAPS[1:])],
            "four_body_extent_xy_mm":[round(max(bodies[r][i+2] for r in CAPS)-min(bodies[r][i] for r in CAPS),3) for i in (0,1)],
            "C13_clear_corridor_D3_to_D4_mm":round(bodies["D4"][0]-bodies["D3"][2],3),
            "C13_needed_corridor_mm":maximum_width + 2 * spacing,
            "native_pin_pitch_mm":pitch,"maximum_rigid_pitch_example_mm":pitch_high,"maximum_lead_diameter_mm":d_max,
            "diagonal_shortfall_even_with_nominal_holes_mm":round(shortfall,6),"board_thickness_mm":plate,
            "shortest_lead_projection_if_seated_flush_mm":round(component["lead_length_nominal_mm"]-component["lead_length_tolerance_plus_minus_mm"]-plate,2),
            "interpretation":"A nominal part can line up. A specimen from the permitted extreme can miss. Positive case gaps show no overlap and fall below the recommended 10 mm to nearby rectifiers. Check actual insertion without force, correct electrode pairing, case temperature on the heat-source side and capacitor self-heating. A fit check alone cannot release the assembly.",
            "prototype_mount":"A separate supported tray can keep these four filters together. Provide a short rail/return pair at each site and keep the two B_PRE branches identifiable. Land both same-end terminals on each electrode. Check the tray, wire loops, supports, access, insulation and clearance in the actual chassis before selecting the assembly. No tray location, height or final layout is verified."}


def figure(data):
    bodies = data["bodies_xyxy_mm"]
    tags = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 450" role="img" aria-labelledby="t d">',
            '<title id="t">Filter capacitors and nearby rectifiers on PowerControl</title>',
            '<desc id="d">Four capacitors have 12.2 mm between neighboring cases. Each lies less than 4 mm from a modeled rectifier body.</desc>',
            '<rect width="800" height="450" fill="#000"/>', '<g font-family="Arial,sans-serif" fill="#fff">',
            '<text x="20" y="30" font-size="21">PowerControl filter and rectifier cases</text>',
            '<text x="20" y="55" font-size="15">Top view • native maximum case outlines • selected neighboring parts shown</text>']
    for ref, (x,y,r,b) in bodies.items():
        cap = ref in CAPS
        tags.append(f'<rect x="{35+4.6*x:.2f}" y="{65+4.6*y:.2f}" width="{4.6*(r-x):.2f}" height="{4.6*(b-y):.2f}" fill="{("#0a252e" if cap else "#8a492a")}" stroke="{("#68dff7" if cap else "#ffb16f")}" stroke-width="1.6"/>')
        cx = 35 + 4.6*(r+x)/2
        cy = 65 + 4.6*(b+y)/2
        tags.append(f'<text x="{cx:.2f}" y="{cy:.2f}" text-anchor="middle" font-size="{17 if cap else 12}">{ref}</text>')
        if cap:
            row = data["positions"][ref]
            tags.append(f'<text x="{cx:.2f}" y="{cy+22:.2f}" text-anchor="middle" font-size="13">{row["pads"][0]["net"]}</text>')
            tags.append(f'<text x="{cx:.2f}" y="{cy+45:.2f}" text-anchor="middle" font-size="13">{row["physical_case_gap_mm"]:.1f} mm to {row["nearest_among_three_rectifiers"]}</text>')
            for p in row["pads"]:
                px,py = p["xy_mm"]
                tags.append(f'<circle cx="{35+4.6*px:.2f}" cy="{65+4.6*py:.2f}" r="4" fill="none" stroke="#d4ffff"/>')
    tags += ['<text x="20" y="418" font-size="15">Panasonic recommends 10 mm to neighboring parts. Capacitor-to-capacitor gap is 12.2 mm.</text>',
             '<text x="20" y="439" font-size="13">Case outlines and pad centers only. Dimensions in the text come from the board file.</text></g></svg>']
    return "\n".join(tags) + "\n"


if __name__ == "__main__":
    report = examine()
    (OUTPUT / "cb509-board-fit.json").write_text(json.dumps(report,indent=2) + "\n")
    (OUTPUT / "cb509-board-fit.svg").write_text(figure(report))
