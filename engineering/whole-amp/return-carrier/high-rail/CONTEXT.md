# Local 15.75 V board temperature

The return thermal modeler owns the matched board comparison. Use the [B geometry](../revision-b/analysis/CONTEXT.md) and [rail stimulus](../../revision-b/rail-drive/CONTEXT.md).

## Inputs
Use one numerical thread. Set PYTHONPATH to the checked LoopViz source. Preserve the full B material and current cache.

## Process
Run solve_rail.py with the external cache, then the drive, endpoint, frequency in kHz, copper, air and step in mm separated by colons. Run the 1 mm grid first. Select the hottest U2, R10 and R13 per control option for refinement. Run again with --check to verify sources, electrical inputs and heat balance. Keep each modeled rail and drive distinct.

## Outputs
Use the [case records](evidence/CONTEXT.md). These results apply only to B copper and the documented local rail. No part or operating voltage is approved.

## Human check
Confirm equal contact assumptions before comparing the two controls. Check front and back heat against the total input at every step. Keep unknown local air, film and junction temperatures separate from the solder interface.

## Matched local contacts

Run rail_pair.py with the cache path followed by b and c. This uses the same 424 kHz endpoint and 33 Ω or ideal contacts on the two boards. Add --check to verify the saved results. Inspect the [matched temperatures](../rail-heat.html#cases) at 0.125 mm. Keep the rail increase separate from the input increase.
