# T05-F field and temperature models

The carrier engineer owns the adapters and local comparisons.

## Inputs
Read the [F seal](../evidence/seal.json), [E model](../../revision-e/analysis/CONTEXT.md), [transfer study](../../../revision-b/transition-fix/index.html) and the current LoopViz checkout. Place large meshes outside this project.

## Process
Use model_f.py with a private cache location. Run paths, then the supply and ground meshes. Use the nominal 160 and 80 µm grids and the thin 80 µm grid. Check the ground and supply terminals by name. Recompute each group with --check. Compare the full J7 path with the previous direct via before applying any support load.

## Outputs
Keep the [compact checks](evidence/CONTEXT.md) here. Never update the previous models in place.

## Human check
Identify J7.1 on the 15 V plane and J7.2 at the start of the separate R1 feed. Trace both sides of R18 and R19. A closed contact comparison does not resolve an open wire, a muted input or an unexpected outage.

## Trace and input power

Run board_view_f.py with the full KiCad CLI path once all 34 solved nets are present. Repeat with --check. Use [the reader check](../../reader/CONTEXT.md) on A and F. Use edge_heat_f.py for the five steady loads separate from the operating sweep. Inspect the [individual and paired rises](../../contact.html#power). Confirm that the simultaneous arithmetic check never appears as an operating load.
