# Combined board records

Keep board identities and calculated results separate from the KiCad sources.

## Inputs
Use [the check scripts](../CONTEXT.md) and [the boards](../../mated-review/CONTEXT.md).

## Process
Use revised.json for the current assembly. Use revised-power.json and revised-geometry.json for Power. Use main and reverb records for the other two drawings. Keep project.json, breaker.json, power-audit.json and power-geometry.json for the rejected Power control.

## Outputs
Preserve compact native readbacks, current paths, heat inputs and the checksums of large external files.

## Human check
Match the Power board hash beginning 4bf7a5ee with the current receipt. The cfe2a91 control exceeded its breaker path budget.

## Capacitor comparison
Use [installed-peaks.json](installed-peaks.json) for the three sets of 107 fields. Use [cooling.json](cooling.json) for the four matched board and airflow combinations. See [the paired model](../installed_surface.py) for the data behind mated-reservoir.json and film-reservoir.json. The files ending in -reservoir-split.json change the individual air and lead paths. Check both currents and both case temperatures. No comparison establishes a core temperature or service life.
