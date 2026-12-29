# Power film fit evidence

The Power layout owner maintains these receipts. Keep the isolated proposal separate from the active assembly.

## Inputs

Use the signed Power board, the original local libraries, the [trial factories](../CONTEXT.md) and the manufacturer dimensions.

## Process

Read [the limited case](limited.json) before the [final project receipt](project.json). Compare the two board hashes. Use [the pin comparison](identity.json) to verify the schematic, all lands, protected traces and no-connects. The [movement list](moves.csv) follows each land and slot by its KiCad identifier. Check [the assembly record](assembly.json) for support disks, tray clearance, capacitor spacing, swept plug bodies and the 17 contours.

## Outputs

Use the current signed review board with the [HTML report](../index.html). Retain only the small receipt for the first trial. The replay factory regenerates the old case on demand.

## Human check

Match both board identifiers before comparing the 0.635 and 1.585 mm webs. Inspect the 1.80 mm capacitor hole hold. Confirm the current clearance and assembly assumptions on actual hardware before any future release. Keep all hardware actions on hold.
