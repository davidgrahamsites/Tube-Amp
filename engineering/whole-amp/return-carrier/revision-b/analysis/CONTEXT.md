# T05-B carrier currents and thermal conduction

The board analysis owner maintains this separate calculation. The issued native files stay under their own seal.

## Inputs
Read the [B candidate](../board/CONTEXT.md), [pin audit](../evidence/identity.json), [A current methods](../../current/CONTEXT.md), [thermal methods](../../thermal/CONTEXT.md) and [control network](../../../revision-b/control-loss/index.html). Load the checked LoopViz source tree on PYTHONPATH. Use one numerical thread.

## Process
Run native_b.py with and without --check. Resolve all 26 signal nets and both output junctions directly from the issued B drawing. Keep the two plane calculations separate. Use the common model cache under a separate T05-B folder. Keep the active contact state distinct from the rail failure test. Never combine board layouts or power from different resistor populations.

## Outputs
Keep [small records](evidence/CONTEXT.md) in this module. Store large arrays in the simulation cache. Keep the assembly, hookup and power holds.

## Human check
Compare the R15 and R16 ground terminals against the B pin audit. Confirm their two plated vias exist. Check that each current and heat calculation identifies the exact B board and resistor values.

## Four control populations

Run planes_b.py with the cache path and the net, copper and pitch separated by colons. Use GND and BENCH_15V at nominal:160, nominal:80 and thin:80. Follow with material_b.py and loads_b.py. Run trays_b.py at 1 mm first, then 0.5, 0.25 and 0.125 mm, using both open and restricted air for each copper case. Repeat with --check. Use fields_b.py to export the [80 B heat views](../../heat-b.html#map). Compare the B population with the three electrical alternatives. Inspect the 0.125 mm peak separately from the 0.25 mm maps.
