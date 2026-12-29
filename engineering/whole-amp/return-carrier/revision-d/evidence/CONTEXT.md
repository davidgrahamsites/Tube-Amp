# T05-D native checks

The verification owner keeps these records separate from the design source.

## Inputs
Use two independent netlist exports, the checked KiCad project, three front plots and five sheet views.

## Process
Match component identities, pad numbers and nets to the [parent C study](../../revision-c/evidence/CONTEXT.md). Check the connection to each revised land. Reject any unlisted copper change.

## Outputs
Retain the identity, geometry, drawings, rule reports and file digests here. Preserve both physical and release flags as false.

## Human check
Find the two R5 lands in each of the three plots. Verify the same 1.00 mm inside gap in all three.
