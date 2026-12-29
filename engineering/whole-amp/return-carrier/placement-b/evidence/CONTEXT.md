# Placement trial evidence

The placement reviewer owns these check results. Keep all temporary native files in the private staging folder.

## Inputs

Read the signed [T05-A reference](../../evidence/seal.json), the candidate board and the KiCad 10 design rule result.

## Process

Compare actual saved geometry after a fill. Confirm the native design rules and all visible labels. Keep only the derived results here.

## Output

Read [the comparison](geometry.json) and [the KiCad 10.0.6 DRC result](drc.json). The separate scratch netlist used the original 59 physical entries with the revised R13 and added R15 and R16. The independent check compared all original conductors, both revision marks, each visible reference, and the filled planes. The front silk and mask plot was inspected at both new resistors.

The KiCad geometric check used `pcb drc --severity-all --all-track-errors --refill-zones --save-board --format json`. It found no violations or unconnected items. The schematic parity array is empty because that check was outside this trial. Do not use this comparison as evidence of schematic parity, an issued board or hardware performance.

## Human check

Verify the 32 pad vias. Compare the two new holes against the positive plane. Check schematic parity on the issuing designer's candidate before any issue.
