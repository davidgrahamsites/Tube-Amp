"""Build the local Hertzon comparison. Preserve the solver keys and verify each plotted value."""
from argparse import ArgumentParser
from pathlib import Path
import shutil

import numpy as np
from hertzon.gui.reports import adaptive_pass_data
from hertzon.model.design import Project
from hertzon.solver.expressions import eval_trace
from hertzon.solver.parametric import _setup_keys, _is_current
from hertzon.solver.results import ResultStore
from cases import SOURCE, CASES, verify_ports
from analyze import assess, read

DESIGNS = {"audio": "Center_20kHz", "audio_rows": "TwoRows_20kHz"}
FILENAME = "T05-K-20kHz.hzn"


def verify(project_file, case, summary):
    p = Project.load(project_file)
    d = p.design(DESIGNS[case])
    verify_ports(d, CASES[case][0])
    folder = project_file.with_suffix(".hznresults") / d.name / "U2"
    assert _is_current(folder, _setup_keys(p, d.name, "U2"))
    data = adaptive_pass_data(ResultStore(folder), "AdaptivePasses")
    rows = summary["points"][0]["history"]
    assert len(data["freq"]) == len(rows)
    assert len(d.reports) == (2 if len(rows)>1 else 0)
    for r, term in zip(d.reports, ("together_dB", "opposite_dB")):
        assert r.solution == "U2 : AdaptivePasses"
        x, y = eval_trace(data, r.traces[0])
        np.testing.assert_allclose(x, [v["step"] for v in rows], atol=1e-8)
        np.testing.assert_allclose(y, [v[term] for v in rows], atol=1e-7, rtol=0)
    print(case, len(d.reports), "native plots checked against", len(rows), "passes")


def package(root, cases, dest):
    dest.mkdir(parents=True, exist_ok=True)
    hzn = dest / FILENAME
    assert not hzn.exists(), "Use an empty output location."
    proj = Project.load(SOURCE)
    proj.designs = []
    checks = {}
    for case in cases:
        folder = Path(read(root / (case + ".summary"))["results"])
        checks[case] = assess(read(folder/"convergence.json"), folder/"LastAdaptive.s4p")
        src = Project.load(root / (case + ".hzn"))
        assert src.materials == proj.materials and src.variables == proj.variables
        d = src.designs[0]
        d.name = DESIGNS[case]
        if len(checks[case]["points"][0]["history"]) > 1:
            d.reports = Project.load(SOURCE).designs[0].reports
            for r in d.reports:
                r.solution = "U2 : AdaptivePasses"
        proj.designs.append(d)
        out = hzn.with_suffix(".hznresults") / d.name / "U2"
        out.mkdir(parents=True, exist_ok=True)
        for f in ("status.json","ports.json","convergence.json","sparams_LastAdaptive.npz"):
            shutil.copyfile(folder/f, out/f)
        for sub in (out, out.parent, out.parent.parent):
            (sub/"CONTEXT.md").write_text(
                "# T05-K adaptive solution\n\n## Inputs\nUse T05-K-sections.hzn and the saved LastAdaptive data.\n"
                "## Process\nHertzon reads the pass matrices from convergence.json.\n"
                "## Outputs\nView both drive patterns against pass number for cases with successive passes.\n"
                "## Human check\nCheck the stop reason and both pickup changes before using a plot.\n")
    proj.open_design = proj.designs[0].name
    proj.save(hzn)
    for case in cases:
        verify(hzn, case, checks[case])


if __name__ == "__main__":
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("destination", type=Path)
    ap.add_argument("cases", choices=DESIGNS, nargs="+")
    a = ap.parse_args()
    package(a.folder, a.cases, a.destination)
