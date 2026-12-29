# T05-H local feedback evidence
The return filter reviewer keeps one receipt per comparison. Raw solver vectors remain in memory.

## Inputs
Use the source hashes in each file. Read [the case definitions](../CONTEXT.md).

## Process
Regenerate with the corresponding script and `--check`. Use the same model for all comparisons.

## Outputs
[Nominal](nominal.json) contains the settled sweeps, steps, bias points and audio changes. [Corners](corners.json) contains component limits and separate controls. [Matched](matched.json) compares G and H at the same loads and example values. [Noise](noise.json) covers the two new feedback resistors alone.

## Human check
Find the lowest U1B phase margin in the component sweep. Verify the clamped two-port result for the same row. Do not count the 15 pF sensitivity as a measured capacitance.
