# T05-C land pattern correction

The carrier designer owns the revised placement and land drawings. Retain the electrically distinct A and B references. Use this candidate to evaluate only the mounting correction.

## Inputs
Read the [B project](../revision-b/board/CONTEXT.md), [B selection](../revision-b/evidence/intent.json), [PTFR drawing, page 3](https://atta.szlcsc.com/upload/public/pdf/source/20250401/FF0B2EF5B31106388F28E532ECCD4B84.pdf#page=3) and [control review](../../revision-b/control-margin/index.html). Use KiCad 10.0.6 and the prior carrier factories.

## Process
Resolve the electrical intent first. Change the four PTFR footprint assignments only. Rebuild the five drawings in a dedicated cache. Use a local library. Check the exported netlist. Inspect the solder land, paste and mask in local coordinates before routing. Refill all zones and run ERC, DRC and schematic parity with warnings and exclusions included. Keep earlier layout and thermal claims separate.

## Outputs
Save a checked [native study](board/CONTEXT.md) and [receipts](evidence/CONTEXT.md) separately. Keep purchase, fabrication, hookup and power on hold.

## Human check
Read the 0603 row. Confirm each pad is 1.00 mm long and 1.20 mm wide, with centers at ±1.00 mm. Check the 1.00 mm inside gap and 3.00 mm outside span. Inspect the copper entry and the R15 return. Verify both original control limitations remain.

## Saved study

Use seal_c.py --check to validate both parent studies and the 14 local project files. Use --replot followed by the KiCad CLI path to compare every aperture in temporary SVG exports. Read the [comparison](../pads.html) and [separate C analysis](analysis/CONTEXT.md). This candidate preserves the B control circuit.
