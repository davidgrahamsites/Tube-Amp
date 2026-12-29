"""Resolve Hertzon bounding-box warnings with independent solid intersections."""
from pathlib import Path
import json
import re
import sys
import gmsh
from hertzon.kernel import occ
from hertzon.model.design import Project


def verify(model, reply):
    project = Project.load(model)
    design = project.designs[0]
    insulators = [obj.name for obj in design.objects if obj.name.startswith(("Sub_", "Fill_"))]
    barrels = [obj.name for obj in design.objects if re.fullmatch("Via[0-9]+", obj.name)]
    pairs = {(a, b) for a in insulators for b in barrels}
    assert len(insulators) == 13 and len(barrels) == 54
    if reply:
        report = json.loads(json.loads(reply.read_text())["content"][0]["text"])
        assert report["ok"]
        warnings = [c["message"] for c in report["checks"] if c["level"] == "warning"]
        actual = [tuple(re.findall("'([^']*)'", msg)) for msg in warnings if "may intersect" in msg]
        assert len(actual) == len(warnings) == len(pairs) and set(actual) == pairs
    for key in insulators:
        steps = [h for h in design.obj(key).history if h.kind == "Subtract" and not h.suppressed]
        assert len(steps) == 1 and set(steps[0].props["Tools"].split(",")) == set(barrels)
    occ.ensure_gmsh("K_vias")
    ctx = occ.build_design(design, design.evaluator(project), names=insulators + barrels)
    assert not ctx.errors, ctx.errors
    def solids(keys):
        result = [tag for k in keys for tag in ctx.built[k] if tag[0] == 3]
        assert len(result) == len(keys)
        assert all(gmsh.model.occ.getMass(*shape) > 0 for shape in result)
        return result
    volumes = solids(barrels)
    checks = []
    for piece in insulators:
        common, _ = gmsh.model.occ.intersect(solids([piece]), volumes,
                                             removeObject=False, removeTool=False)
        overlap = [tag for tag in common if tag[0] == 3]
        assert not overlap, (piece, overlap)
        checks.append(dict(slab=piece, via_count=len(barrels), shared_volumes=len(overlap)))
    gmsh.finalize()
    print(json.dumps(dict(warnings_matched=len(pairs) if reply else None,
                          method="OpenCASCADE solid intersection after via subtraction",
                          checks=checks), indent=2))


if __name__ == "__main__":
    assert __debug__
    verify(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
