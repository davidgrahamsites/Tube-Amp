# Early rail current and heat

The thermal designer owns these calculations. The [Power project](../early-review/CONTEXT.md) controls copper and pads. Keep the parent discharge board and all Main and Reverb files unchanged.

## Inputs
Read the [native source](../early-feed/CONTEXT.md), the [discharge thermal model](../can-performance/CONTEXT.md) and the [pickup limits](../../revision-b/early-discharge/index.html). Use the existing LoopViz checkout. Supply the same external cache root as the other heat jobs.

## Process
Verify the source hashes. Use plane_early.py for the 75 µm full ground reference. Keep the two internal slots and the new resistor pins in the material and copper models. Separate the relay and return currents from the three new discharge resistors. Repeat the recorded checks.

## Outputs
Keep receipts in [evidence](evidence/CONTEXT.md). Save large intermediate grids only in the external cache. Keep the published material and solver code separate.

## Human check
Compare the ground source, sink and raster with the parent study. Check the B_PRE and B_EARLY injection signs. Do not treat a steady calculation as a discharge pulse or a component temperature.
