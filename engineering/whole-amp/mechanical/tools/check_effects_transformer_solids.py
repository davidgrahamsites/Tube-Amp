"""Use the saved floor assembly to cross-check the two-speaker floor comparison."""
import json
from hashlib import sha256
from pathlib import Path

import FreeCAD as App
import Part

REVIEW = Path(__file__).resolve().parents[1] / "review"


def main():
    source = REVIEW / "floor-transformer.FCStd"
    report = REVIEW / "effects-transformer-floor.json"
    data = json.loads(report.read_text())
    register = json.loads((REVIEW.parent / "fit-register.json").read_text())
    candidate = register["speaker_adapter_option"]
    document = App.openDocument(str(source))
    try:
        mains = document.getObject("MainsTransformerBody").Shape
        strip = document.getObject("TrialPlugAndBendReserve").Shape
        y0, z0 = data["trial_yz_mm"]
        height = data["body_mm"][2]
        cx, cz = data["speaker_axis_xz_mm"]
        ragin = Part.makeCylinder(candidate["frame_diameter_mm"]/2,
                                  max(candidate["depth_earlier_mm"],candidate["depth_current_mm"]),
                                  App.Vector(cx,candidate["adapter_thickness_mm"],cz),App.Vector(0,1,0))
        reference = document.getObject("ReferenceBasketEnvelope").Shape
        checks = []
        for row in data["cases"]:
            neighbor = mains if row["neighbor"] == "mains" else strip
            speaker = ragin if row["speaker"] == candidate["driver"] else reference
            # For short positions, test against the speaker with the case flush to the obstacle.
            flush_x = neighbor.BoundBox.XMax if row["neighbor"] == "mains" else neighbor.BoundBox.XMin-row["width_mm"]
            x0 = row.get("left_edge_mm",flush_x)
            part = Part.makeBox(row["width_mm"],row["depth_mm"],height,App.Vector(x0,y0,z0))
            gap_neighbor = part.distToShape(neighbor)[0]
            gap_speaker = part.distToShape(speaker)[0]
            intersection = part.common(speaker).Volume
            if row["body_clears"]:
                ok = (abs(gap_neighbor-row["best_equal_gap_mm"]) < 1e-5
                      and abs(gap_speaker-gap_neighbor) < 1e-5 and intersection < 1e-7)
            else:
                ok = gap_neighbor < 1e-6 and intersection > 0
            if not ok:
                raise ValueError(f"Solid check differs for {row}")
            checks.append({"speaker":row["speaker"],"side":row["neighbor"],"width_mm":row["width_mm"],
                           "x_mm":x0, "gap_speaker_mm":gap_speaker,"gap_neighbor_mm":gap_neighbor,
                           "speaker_envelope_overlap_mm3":intersection})
        result = {"checkpoint":"CB-460","freecad":App.Version()[:3],"physical_fit_verified":False,
                  "calculation_sha256":sha256(report.read_bytes()).hexdigest(),
                  "floor_assembly_sha256":sha256(source.read_bytes()).hexdigest(),"checks":checks}
        (REVIEW/"effects-transformer-solid-checks.json").write_text(json.dumps(result,indent=2)+"\n")
        print("Verified",len(checks),"placements against FreeCAD solids.")
    finally:
        App.closeDocument(document.Name)


if __name__ == "__main__":
    main()
