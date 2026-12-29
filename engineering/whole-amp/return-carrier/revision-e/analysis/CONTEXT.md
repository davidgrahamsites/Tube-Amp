# T05-E current, field and heat calculations

The carrier analysis owner keeps the numerical source here.

## Inputs
Read the [T05-E seal](../evidence/seal.json), [prior methods](../../revision-d/analysis/CONTEXT.md) and [field contract](../../timing/CONTEXT.md). Use the same LoopViz revision and one numerical thread per process.

## Process
Use model_e.py CACHE paths to check every signal and output path. Use GND and BENCH_15V with nominal:160, nominal:80 and thin:80. Repeat with --check. Isolate carrier-e and t05-e cache records. Keep the parent records intact.

## Outputs
Retain compact [results](evidence/CONTEXT.md) separately. Keep large waveforms and thermal arrays outside the project.

## Human check
Compare MID_RAW and BIAS5. Confirm the full copper break between the two R17 pads before crediting a change in capacitance or loss. Preserve the hardware holds.

## Current and heat replay

Use thermal_e.py CACHE grids and then loads. Run each combination of nominal or thin, 1, 0.5, 0.25 or 0.125 mm, and open or restricted, in that order from coarse to fine. Separate fields with a colon. Use compare_e.py after the 16 groups. Run fields_e.py CACHE to export the 80 views. Repeat with --check. Match the pad groups and inspect the hottest case in [the map](../../heat-e.html).

## Separate R17 checks

Use window_e.py to compare the local copper before reusing a D field solution. Run normal_bias.py CACHE for two independent starting estimates on every before and after pair. Use r17_e.py CACHE to project both R17 powers on the solder lands. Repeat with --check. The [comparison](../../input-change.html#dc) separates a guess from a solved voltage. Never rely on a transient fallback to establish the DC result. Check the model against the actual bench configuration before applying any result.
