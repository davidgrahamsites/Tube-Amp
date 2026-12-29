# Power review footprints

The Power layout owner maintains this separate review project.

## Inputs
Read the [layout correction](../../../power-fit/index.html), [native factory](../../../power-fit/CONTEXT.md) and [signed design](../../../boards-review/CONTEXT.md).

## Process
Compare [SQP10_P56](SQP10_P56.kicad_mod) against the drawing for the Yageo SQP10A. Retain both 1.30 mm holes at 56.00 mm pitch. Keep the parent projects intact. Resolve the project-relative libraries before running KiCad.

## Outputs
Use the [project receipt](../../../power-fit/evidence/project.json) and [pad comparison](../../../power-fit/evidence/pads.csv). Keep purchasing, fabrication, assembly and operation on hold.

## Human check
Check the R803 pin 1 center at X 379.00 and Y 42.00 mm. Check R804 pin 1 at X 334.15 and Y 78.50 mm. Verify the separate 10 mm capacitor spacing recommendation in the review.
