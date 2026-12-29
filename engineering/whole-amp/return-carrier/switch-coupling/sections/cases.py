"""Rebuild one U2 test case from the original four-port study."""
from argparse import ArgumentParser
from pathlib import Path
import json
import sys

from hertzon.model.design import Assignment, Project

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from model import PORTS, board, section

SOURCE = HERE.parent / "evidence/T05-K.hzn"
# KiCad XY limits, mm. Y increases toward the bottom of the board.
CASES = {
    "audio_rows": ((146, 93.98, 161.8, 100.05), 12, 11),
    "audio": ((146, 95, 161.8, 100.05), 12, 7),
    "low": ((146, 95, 161.8, 100.05), 21, 7),
    "pads": ((149.27, 96.6, 158.74, 100.06), 24, 4),
    "whole": ((140, 89, 171, 108), 8, 54),
    "center": ((146, 95, 161.8, 100.05), 10, 7),
    "extended": ((146, 95, 161.8, 100.05), 21, 7),
    "wider": ((146, 93.15, 161.8, 100.85), 10, 19),
    "band": ((146, 93.98, 161.8, 100.05), 17, 11),
}
PINS = [(156.8, 97.975), (156.8, 99.275), (151.2, 97.975), (151.2, 98.625)]


def reduce_dielectric(project):
    """Replace only a contiguous, uniform rectangular stack with identical hole cuts."""
    design = project.designs[0]
    slabs = [o for o in design.objects if o.name.startswith(("Sub_", "Fill_"))]
    assert len(slabs) == 13
    materials = project.to_dict()["materials"]
    properties = {m["name"]: {k: v for k, v in m.items() if k not in ("name", "color", "description")}
                  for m in materials}
    variables = design.variables
    faces = []
    for slab in slabs:
        assert slab.solve_inside and slab.history[0].kind == "CreateBox"
        assert properties[slab.material] == properties[slabs[0].material]
        assert slab.history[1:] == slabs[0].history[1:]
        props = slab.history[0].props
        assert all(props[k] == slabs[0].history[0].props[k] for k in ("XSize", "YSize"))
        x, y, z = props["Position"].split(",")
        assert x == y == "0"
        terms = set(variables[z].split(" + "))
        faces.append((terms, terms | {props["ZSize"]}))
    faces.sort(key=lambda pair:len(pair[0]))
    assert faces[0][0] == {"stk_B_Cu_t"}
    assert all(a[1] == b[0] for a, b in zip(faces, faces[1:]))
    assert faces[-1][1] == set(variables["stk_F_Cu_z"].split(" + "))
    assert variables["stk_B_Cu_zs"] == "stk_B_Cu_z + stk_B_Cu_t"
    assert variables["stk_F_Cu_zs"] == "stk_F_Cu_z"
    assert variables["stk_B_Cu_z"] in ("0", "0mm")
    design.objects = [o for o in design.objects if o not in slabs[1:]]
    slabs[0].history[0].props.update(Position="0,0,stk_B_Cu_zs", ZSize="stk_F_Cu_zs-stk_B_Cu_zs")


def verify_ports(design, bounds):
    assert [e.name for e in design.excitations] == ["U2_pad" + s.split(".")[1] for s in PORTS]
    for i, (port, (x, y)) in enumerate(zip(design.excitations, PINS), 1):
        assert port.enabled and port.props["Impedance"] == "50ohm"
        assert int(port.props["PortNumber"]) == i
        line = port.props["IntegrationLine"].split(";")
        assert len(line) == 2
        for point, plane in zip(line, ("stk_In1_Cu_zs", "stk_F_Cu_zs")):
            u, v, z = point.split(",")
            assert z == plane
            assert abs(float(u) + bounds[0] - x) < 1e-8
            assert abs(bounds[-1] - float(v) - y) < 1e-8


def build(case, filename):
    bounds, limit, vias = CASES[case]
    ref = Project.load(SOURCE)
    d = ref.designs[0]
    plan = section(True)
    if case == "whole":
        project = ref
    else:
        left, top, right, bottom = bounds
        plan.crop = (left/1000, -bottom/1000, right/1000, -top/1000)
        plan.origin = plan.crop[:2]
        project = Project()
        d = project.designs[0]
        d.units = "mm"
        d.name = ref.designs[0].name
        report = board.build(project, d, plan)
        assert not report.warnings and not report.ports_not_made
        d.objects.append(ref.designs[0].obj("Region"))
        d.boundaries.append(ref.designs[0].boundaries[-1])
        d.setups = ref.designs[0].setups
    verify_ports(d, bounds)
    assert sum(o.name.startswith("Via") for o in d.objects) == vias
    assert len(d.boundaries) == 9 and d.boundaries[-1].kind == "Radiation"
    reduce_dielectric(project)
    d.reports = []
    st = d.setups[0]
    st.sweeps = []
    st.props.update(Frequency="200MHz", MinimumPasses="3", MaximumPasses=str(limit),
                    PercentRefinement="10", MinimumConvergedPasses="2")
    if case in ("audio", "audio_rows"):
        st.props["Frequency"] = "20kHz"
    if case == "low":
        st.props["Frequency"] = "10MHz"
    if case == "pads":
        # Local check of the short U2 pad launches, with the signal vias outside the window.
        st.props["PercentRefinement"] = "7"
        for name, objects, length in [
            ("Ports", [port.objects[0] for port in d.excitations], "0.05mm"),
            ("Copper", [o.name for o in d.objects if o.name.startswith("F_Cu_")
                        and any(net in o.name for net in ("LINN", "LINP", "OUTNL", "OUTPL"))], "0.15mm")]:
            assert len(objects) == 4
            d.mesh_ops.append(Assignment(name, "Length Based On Selection",
                              {"MaxLength": length, "RestrictElements": "False"}, objects=objects))
    project.save(filename)


if __name__ == "__main__":
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("case", choices=CASES)
    ap.add_argument("filename", type=Path)
    args = ap.parse_args()
    if args.filename.exists():
        ap.error("Use a new scratch file.")
    build(args.case, args.filename)
