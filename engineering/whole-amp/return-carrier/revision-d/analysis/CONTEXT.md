# T05-D current, field and heat calculations

The carrier analysis owner keeps the numerical source here.

## Inputs
Read the [T05-D seal](../evidence/seal.json), [prior methods](../../revision-c/analysis/CONTEXT.md) and [field contract](../../timing/CONTEXT.md). Use the same LoopViz revision and one numerical thread per process.

## Process
Use model_d.py CACHE paths to check every signal and output path. Use GND and BENCH_15V with nominal:160, nominal:80 and thin:80. Repeat with --check. Isolate carrier-d and t05-d cache records. Keep the parent records intact.

## Outputs
Retain compact [results](evidence/CONTEXT.md) separately. Keep large waveforms and thermal arrays outside the project.

## Human check
Compare DIV and SUM_LP on both boards. Check the two wider R5 lands before crediting a change in capacitance or loss. Preserve the hardware holds.

## Current and heat replay

Use thermal_d.py CACHE grids and then loads. Run each combination of nominal or thin, 1, 0.5, 0.25 or 0.125 mm, and open or restricted, in that order from coarse to fine. Separate fields with a colon. Use compare_d.py after the 16 groups. Run fields_d.py CACHE to export the 80 views. Repeat with --check. Match the pad groups and inspect the hottest case in [the map](../../heat-d.html).
