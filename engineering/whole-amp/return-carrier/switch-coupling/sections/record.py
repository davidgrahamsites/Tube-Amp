"""Capture completed cases without overwriting the original model or retaining temporary meshes."""
from pathlib import Path
from argparse import ArgumentParser
from hashlib import sha256
import json
import shutil

from hertzon.model.design import Project
from hertzon.solver.parametric import _setup_keys, _is_current

from cases import HERE, CASES, verify_ports
from analyze import read, assess, report


def record(work, name, dest):
    meta = read(work / (name + ".summary"))
    src = Path(meta["results"])
    given = work / (name + ".hzn")
    model = Project.load(given)
    d = model.designs[0]
    bounds, limit, vias = CASES[name]
    verify_ports(d, bounds)
    assert meta["reference_impedance_ohm"] == 50
    assert meta["solution"] == "LastAdaptive"
    assert meta["ports"] and all(v["name"] == e.name for v, e in zip(meta["ports"], d.excitations))
    assert read(src / "status.json")["state"] == "done"
    assert _is_current(src, _setup_keys(model, d.name, "U2"))
    conv = read(src / "convergence.json")
    assert not conv.get("running")
    assert conv["frequencies"] == [20e3 if name in ("audio", "audio_rows") else 10e6 if name == "low" else 200e6]
    assert len(conv["passes"]) == meta["passes"] <= limit
    assert conv["converged"] == meta["converged"]
    assert (src / "LastAdaptive.s4p").read_bytes() == (work / (name + ".s4p")).read_bytes()
    result = assess(conv, src / "LastAdaptive.s4p")
    result.update(bounds_mm=list(bounds), vias=vias, max_steps=limit,
                  model_sha256=sha256(given.read_bytes()).hexdigest(),
                  elapsed_s=meta["seconds"], profile_MB=max(v["memory"] for v in read(src / "profile.json")))
    log = (src / "solver.log").read_text()
    assert log.count("Adding ThinConductor") >= 8
    assert "empty selection, skipped" not in log
    result["mesh_warning"] = "initial mesh has defects" in log
    files = {"s4p": "LastAdaptive.s4p", "json": "convergence.json", "log": "solver.log"}
    dest.mkdir(parents=True, exist_ok=True)
    for ext, f in files.items():
        shutil.copyfile(src / f, dest / (name + "." + ext))
    (dest / (name + "-analysis.json")).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    report(name, result)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("names", nargs="+", choices=CASES)
    args = parser.parse_args()
    for key in args.names:
        record(args.folder, key, args.dest)
