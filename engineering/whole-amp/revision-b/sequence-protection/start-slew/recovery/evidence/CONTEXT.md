# Keep numerical recovery evidence

The T06 supply reviewer owns these compact model records.

## Inputs

Use [the replay contract](../CONTEXT.md) and the prior [stop records](../../evidence/CONTEXT.md).

## Process

Preserve the old row index and source file for each earlier stop. Preserve the original integration method and maximum time step in the matching replay. Keep pilot checks, tighter tolerances and previous controls separate from case counts.

## Outputs

- [Lane 0](lane-0.json) and [lane 1](lane-1.json) hold the 42 direct replacements and control runs. Each row contains both circuit identities and the independent meter readings.
- [Tighter 1 µs runs](precision-0.json) and [tighter 0.25 µs runs](precision-1.json) record the separate 14 stops after all three tolerances were tightened.
- [Relative tolerance probes](probe-0.json) and [paired probes](probe-1.json) isolate sensitivity to the relative tolerance. [Current](absolute-0.json) and [voltage](absolute-1.json) probes check individual absolute tolerances.
- [Strict solver checks](strict-probe-0.json) and [paired checks](strict-probe-1.json) keep the six failed alternatives on case 60.
- [1 µs roots](roots-0.json) and [0.25 µs roots](roots-1.json) compare the original and refined switch solutions at every accepted time point.
- [Current-copy variant](cccs.json) and [voltage-copy variant](helper.json) compare diagnostic approaches. Do not count these pilot repeats as additional coverage.
- [Summary](summary.json) links the case comparisons to the input and output digests.

## Human check

Compare each source row in the new map with its original ID and step. Keep a numerical stop separate from an electrical failure and a physical observation.
