# Integrated board current and heat

The thermal model owner checks the three assembled projects. Use the native designs from [the board set](../board-set/CONTEXT.md). The final current geometry takes precedence over earlier thermal studies.

## Inputs
Use the [native board receipt](../board-set/evidence/project.json), [C12 equivalent resistance](../../revision-b/early-discharge/index.html), the discharge review loads, the [tray coordinate trial](../fit/trial.json) and the [LoopViz inputs](../early-heat/CONTEXT.md). Keep the external cache separate. CACHE below means the model folder. Use a single numerical worker per process.

## Process
1. Run measure_board.py with the bundled KiCad Python and check its exit code. Use the LoopViz project environment for the other jobs.
2. Run binding.py CACHE plane and binding.py CACHE paths. Recheck the 111 unchanged original networks by copper hash. Measure changed networks and both new links independently. Run grid_board.py CACHE.
3. Run reverb_pose.py. Compare the proper rotations at the same local pin coordinates. Only use the old reflected orientation as a control.
4. Run assembly_cases.py CACHE with a placement, @, cooling case, and grid. One example is raised@target:2. Use target and shielded at 1 and 0.5 mm. The 2 mm checks use target cooling only. Use --sample for one 220 V Drive case. Repeat the completed calculations with --check.

## Outputs
Read the compact [evidence](evidence/CONTEXT.md). Full grids and run records live in CACHE/board/assembled. Keep individual board results, contact temperatures, lead temperatures, and junction estimates separate.

## Human check
Trace the B_PRE current through R17 and R550. Confirm that current enters the B_EARLY copper at R552.2. Add the heat from all four resistors and compare it with the original resistor power. Confirm the upright Reverb orientation and connector access before using the heat map. No result authorizes operation.
