"""Build the local T05-K U2 coupling case with the Hertzon 0.4.28 PCB importer."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

from hertzon.model.design import Assignment, Project, Report, Setup, Sweep
from hertzon.pcbimport import board

SOURCE = Path(__file__).resolve().parents[1] / "revision-k/board/T05_Return.kicad_pcb"
EXPECTED = "b943a5289e8286b1c34a979b0fda41285cbf8f3eb5f64ddec51d1d9ee9e0c326"
PORTS = ["U2.23", "U2.21", "U2.10", "U2.11"]
FREQUENCIES = (10, 25, 50, 100, 150, 200)


def section(power):
    assert sha256(SOURCE.read_bytes()).hexdigest() == EXPECTED
    pl = board.plan(*board.load([SOURCE], arcs=True), arcs=True)
    # File coordinates are meters with Y inverted. Include the complete four signal nets.
    pl.crop = (0.140, -0.108, 0.171, -0.089)
    pl.origin = pl.crop[:2]
    pl.nets = ["*/OUTPL", "*/OUTNL", "LINP", "LINN", "GND"]
    if power:
        pl.nets.extend(["VP", "V3"])
    pl.ports = PORTS
    pl.reference = "GND"
    for layer in pl.copper_files().values():
        for net, shape in pl.imported_nets(layer).items():
            if net.split("/")[-1] in ("OUTPL", "OUTNL", "LINP", "LINN"):
                assert board.box(*pl.crop).contains(shape), net
    return pl


def build(opts):
    project = Project()
    d = project.designs[0]
    d.name = "T05_K_U2"
    d.units = "mm"
    pl = section(not opts.no_supply)
    rep = board.build(project, d, pl)
    print(rep.text(), flush=True)
    assert [a["pad"] for a in rep.ports] == PORTS
    assert all(a["reference_layer"] == "In1.Cu" for a in rep.ports)
    assert not rep.ports_not_made and not rep.warnings
    pad = {axis: f"{opts.air}mm" for axis in ("+X", "-X", "+Y", "-Y", "+Z", "-Z")}
    d.add_object("CreateRegion", "Region", PaddingType="Absolute Offset", **pad)
    d.boundaries.append(Assignment("Rad", "Radiation", {}, objects=["Region"]))
    if opts.local_mesh:
        signal = [o.name for o in d.objects if o.name.startswith(("F_Cu_", "B_Cu_"))
                  and any(x in o.name for x in ("_LINP_", "_LINN_", "_OUTPL_", "_OUTNL_"))]
        ports = [e.objects[0] for e in d.excitations]
        assert len(signal) == 8 and len(ports) == 4
        for name, objects, size in (("Signals", signal, "0.20mm"), ("Launches", ports, "0.075mm")):
            d.mesh_ops.append(Assignment(name, "Length Based On Selection",
                                         {"MaxLength": size, "RestrictElements": "False"}, objects=objects))
    sw = Sweep("EdgeBand")
    sw.props.update(SweepType="Discrete", Distribution="Single Points",
                    Points=";".join(f"{mhz}MHz" for mhz in FREQUENCIES), Parallel="False")
    st = Setup("U2", sweeps=[sw])
    st.props.update(Frequency="200MHz", MinimumPasses="2", MaximumPasses=str(opts.passes),
                    MaximumDeltaS="0.002", PercentRefinement="20", BasisOrder="Zero Order",
                    SaveFields="False", Threads="3")
    d.setups.append(st)
    # The CLI strips reports from the temporary solve. They read the saved complex data.
    diff1 = "(S(3,1)-S(4,1))"
    diff2 = "(S(3,2)-S(4,2))"
    for label, sign in (("Outputs together", "+"), ("Outputs opposed", "-")):
        trace = f"dB(({diff1}{sign}{diff2})/2)"
        d.reports.append(Report(label, "Rectangular", "U2 : EdgeBand", [trace]))
    project.save(opts.output)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--air", type=int, default=10)
    parser.add_argument("--passes", type=int, default=3)
    parser.add_argument("--no-supply", action="store_true")
    parser.add_argument("--local-mesh", action="store_true")
    build(parser.parse_args())
