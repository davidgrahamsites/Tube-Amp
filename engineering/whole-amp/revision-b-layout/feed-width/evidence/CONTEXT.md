# BRK_OUT measurement receipt

The Power layout owner keeps computed data in this folder. No physical measurement has been made.

## Inputs
Read [the held Power result](../../installed-heat/evidence/breaker.json), [branch definitions](../../evidence/power-branches.json) and [routing procedure](../CONTEXT.md).

## Process
Use [screen.py](../screen.py) with the three original current groups, their original grids and a second 0.05 mm grid. Keep the 0.25 A current and 25 mΩ limit. Check the job with all native board rules enabled.

## Outputs
Use [screen.json](screen.json) for both board IDs, the changed copper set and all seven nominal and reduced copper results. Keep board copies out of this folder.

## Human check
Compare the maximum reduced resistance on each grid with the 22 mΩ design target and 25 mΩ limit. Verify the new route on [the drawing](../feed.svg) and review outstanding holds in [the report](../index.html).
