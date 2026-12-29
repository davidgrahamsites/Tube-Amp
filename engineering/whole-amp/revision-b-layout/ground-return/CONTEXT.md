# Ground path around JP025

The Power layout owner checks the J1107.1 to C29.2 return. Use the signed film assembly as the starting drawing. Keep test copper outside the signed board sets.

## Inputs
Read the [film geometry](../film-heat/CONTEXT.md), the checked parent board, the KiCad rules and the complete return-plane solve. Use the same two endpoints and stack for all comparisons.

## Process
Run the [temporary KiCad trial](return_trial.py) on the same 59 project files. Leave placement, pad geometry, net names, slots and electrical connections intact. Refill copper. Check all rule severities and schematic parity. Repeat the full ground solution on the passing candidate. Compare all affected traces and thermal inputs before using a new drawing.

## Outputs
Keep trial inputs and [validation receipts](evidence/CONTEXT.md) separate. Use the model cache for temporary boards.

## Human check
Follow the branch through the gap between J1111 and JP025. Inspect both via annuli and the nearest high-voltage contacts. Confirm no track or other copper shortens the required clearance or surface path.
