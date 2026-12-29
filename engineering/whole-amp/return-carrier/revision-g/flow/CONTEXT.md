# T05-G current and heat

The board analysis owner applies a saved electrical load to the held G copper. Keep all supply qualification outside this module.

## Inputs
Use the [T05-G project](../board/CONTEXT.md), [current budget](../transitions/index.html), [older bridge load](../../revision-f/analysis/CONTEXT.md) and the existing fitted-switching trace. The trace stays in the model cache.

## Process
Use sources.py to assign a single named stress condition. Use foil_case.py to solve selected copper paths from signed terminal currents with LoopViz. Apply the resulting losses to the eight copper layers with plate_case.py. Use the same heat sources for both cooling boundaries. Keep working arrays outside the project.

## Outputs
Use export_case.py to check the cache hashes and write the display data. Read model.js for the board data interface. Read draw.js for the layer plot and controls.js for the probes. Run flow_test.cjs to check both cases on the [heat map](index.html#flow).

Store the [calculation records](evidence/CONTEXT.md) and the display data with this study. Preserve unsupported operating currents as unknown. Do not issue parts or hardware from this screen.

## Human check
Trace the winding pair to L1 and L2. Trace the selected switching return through C17, C18 and C20. Compare the integrated tile losses with terminal power. Compare heat removed on the two faces with the power applied. Check the assumptions for the VA and V3 load locations.
