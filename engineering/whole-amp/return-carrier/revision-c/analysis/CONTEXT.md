# T05-C foil and heat calculations

The carrier analysis owner maintains the numerical inputs here. Leave all issued files in the parent folder intact.

## Inputs
Use the [C board](../board/CONTEXT.md), [eight dimensions](../evidence/geometry.json) and [B model](../../revision-b/analysis/CONTEXT.md). Install the same LoopViz revision and set one numerical thread per job.

## Process
Use model_c.py with the external model cache and paths. Then solve GND and BENCH_15V at nominal:160, nominal:80 and thin:80. Pass the net first, as in GND:nominal:160. Repeat with --check. Route every carrier cache write to carrier-c. Keep external stimulus inputs shared.

## Outputs
Place the small records in [evidence](evidence/CONTEXT.md). Keep full arrays for the planes and heat solutions outside the project.

## Human check
Inspect R15.2 at the new ground location. Compare its resistance with the B result. Verify both ends of every unchanged output and the shape of both inner planes. Keep all hardware holds.

## Thermal replay

Use thermal_c.py with the cache path and grids, then loads. Follow with mode, pitch and air separated by colons. Start with 1 mm. Repeat at 0.5, 0.25 and 0.125 mm for thin and nominal copper and both air cases. Repeat with --check. Run fields_c.py with the cache path and compare_c.py without arguments. Repeat both with --check. Inspect the [heat map and local comparisons](../../heat-c.html).
