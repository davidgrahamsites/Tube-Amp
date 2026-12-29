# Board and package adapters

Integration owns this part of the [assembly review](../CONTEXT.md).

## Inputs
B1-T Main, Power and Control and Reverb. Use T05-K separately. Use the KiCad library and linked manufacturer drawings.

## Process
Use read-only KiCad extraction. Check link targets, footprint type, pin coordinates and local orientation before building any missing package. Use FreeCAD without a graphical session.

## Outputs
Write STEP solids in ../packages and inspection receipts in ../evidence. Preserve the original boards.

## Human check
Open a socket and an axial resistor. Match lead 1 and all bent leads to the source board. Compare dimensions with their source drawings.
