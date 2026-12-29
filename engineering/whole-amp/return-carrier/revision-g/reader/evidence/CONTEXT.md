# T05-G board reader data

## Inputs
Use the drawing and evidence files named by [the exporter](../export_map.py).

## Process
Run the exporter. Compare the saved JavaScript data with a fresh native read using the check option.

## Outputs
Use copper.js only with the board identified by its stored hash. Keep generated data separate from display controls.

## Human check
Confirm the first twelve characters of the hash against the [native record](../../evidence/geometry.json). Verify the five filled areas.
