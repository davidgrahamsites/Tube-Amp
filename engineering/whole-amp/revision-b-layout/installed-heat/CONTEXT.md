# Combined board checks

Check the corrected KiCad set. Keep each rejected drawing reproducible.

## Inputs
Start with [the review projects](../mated-review/CONTEXT.md). Use the separate Power fit, Main access and Reverb plug drawings as controls.

## Process
Run corrected.py with the KiCad CLI path and --control for the earlier set. Use --check for the corrected Power drawing. Run corrected_readback.py --check under KiCad Python. Keep the original integrate_boards.py, native_readback.py and screen_breaker.py for the control only. Use revised_main.py with the model folder and grid, paths or plane. Use power_material.py, power_paths.py and power_ground.py with the model folder. Repeat each calculation with --check.

## Outputs
Read the [saved records](evidence/CONTEXT.md). Keep temporary matrices and full-size temperature grids in the external model cache.

## Human check
Compare the BRK_OUT path with the 25 mΩ limit. Check both U5 feeds. Match the current paths and copper masks to the same drawing.

## Compare the capacitor surfaces
Keep the thermal matrices in the external MODEL cache. Run `installed_surface.py MODEL mated --check` and repeat for film. Run `installed_peaks.py MODEL --check` to compare the 321 existing fields, including the wider +15 V feed. Run `cooling.py --check` to verify heat flow at both surfaces and read the [cooling comparison](reservoir.html).

Check the 132 V Drive case first. Compare C29 and C30 separately. Check the lead and air powers against total loss. Leave C26 case temperature open. The wider +15 V drawing has its own board field. Keep its pad temperatures separate from the other layouts’ case temperatures.
