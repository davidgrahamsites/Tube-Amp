# T05-G local KiCad resistor lands

## Inputs
The package study owns these two lands. Read the [T05-F originals](../../../revision-f/board/T05_Study.pretty/). Retain the exact manufacturer land geometry and drawing references.

## Process
Use the G_Control library name. Verify both files against F byte for byte. Resolve all other package names from the installed KiCad 10 libraries.

## Outputs
Supply two nonpolar resistor patterns to the parent board study. Keep all board work outside this folder.

## Human check
Check the total copper span of each pair of pads. Expect 3.00 mm for the RESI PTFR and 4.60 mm for the Panasonic ERA8. Keep a separate check for the final board land and paste layers.
