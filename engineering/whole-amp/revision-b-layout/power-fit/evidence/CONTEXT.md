# Power fit receipts

The Power layout owner maintains these review files. Keep native designs in the [Power project](../../power-fit-review/CONTEXT.md).

## Inputs
Use the [signed baseline](../../board-set/evidence/project.json), [Power geometry](../../board-heat/evidence/power-geometry.json) and [plug study](../../board-fit/power.json). Use the [native factory](../issue.py) with KiCad 10.0.6.

## Process
Compare all source hashes before a fresh fill. Export both schematic pin sets. Check board tracks, all pads, no-connect pins, tool severities, library paths and schematic parity. Run the separate mechanical check after the board checks. Keep measured values distinct from modeled clearances.

## Outputs
Read [project.json](project.json) for native hashes and KiCad results. Read [identity.json](identity.json) for matched parts, placements and pins. Read [mechanical.json](mechanical.json) for physical projections, maker dimensions and assumptions. Compare [pads.csv](pads.csv) with [spacing.json](spacing.json) for the moved sites, route lengths and capacitor neighbor gaps. [page.json](page.json) identifies the matched schematic images.

## Human check
Compare the R803 and R804 part numbers and lead pitch with the current order candidates. Confirm the board digest on all receipts matches. Check the nearest plug gaps and the service sequence in [the review](../index.html). Keep hardware on hold.
