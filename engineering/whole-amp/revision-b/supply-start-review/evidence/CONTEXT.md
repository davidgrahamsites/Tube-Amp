# B1 supply model results

Owner is the supply reviewer. Keep compact, reproducible simulation results only.

## Inputs
Use the [supply study](../CONTEXT.md), its board checks, source model and simulation case list.

## Process
Regenerate the results with the study runner. Match the board hash, solver version, input cases and terminal names. Keep diagnostic controls separate from the nominal design.

## Outputs
Use the [result file](results.json) and [report](../index.html). Preserve failed cases. Do not store raw waveforms or vendor models here.

## Human check
Open a high-line case. Confirm the source voltage, frequency, maximum time step and completion time. Distinguish a failed test from an incomplete simulation.
