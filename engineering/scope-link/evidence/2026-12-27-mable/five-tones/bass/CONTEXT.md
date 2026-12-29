# Second reference at 40 and 20 Hz

## Inputs
The [first pass](../series/CONTEXT.md) showed 7.514 and 7.187 Vpp across the load at 710 mVpp drive. These readings stayed below the earlier 1 kHz output at the same drive. Both sine fits had less than 2.4% residual and stayed within the display. Both generator outputs were off before the repeat.

## Process
Use the original 200 mVpp reference and the same 1 Vpp ceiling. Require agreement within 1 dB with the opening series through 710 mVpp. Check changes above 500 mVpp against that additional reference. Stop for a 1 dB drop, a 2 dB increase against the second reference, a step change over 0.85 dB beyond 710 mVpp, excessive residual, an output greater than 11.8 Vpp or the other acquisition checks. The 200 mVpp reference remains in the results.

## Outputs
The [summary](summary.csv) includes the initial, middle and return comparisons. Inspect the [log](live.log), [points](points.csv), [frames](frames.csv) and [fresh off query](independent.jsonl).

## Human check
Inspect [40 Hz](40-6-1.png) and [20 Hz](20-6-1.png) at the ceiling. Compare with the [final screen](off.png). Both probes stayed on the output. Keep this test separate from an actual winding gain measurement.
