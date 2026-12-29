# Slot and hardware clearance receipts

The Power and Control designer owns this record. Use [the layout factory](../../CONTEXT.md) for replay.

## Inputs
Read the original [project](../project.json), the discharge board and the revised slot layout.

## Process
Compare both exported pin tables. Verify that the native project differs from the first slot project only on the PCB. Check all enabled rules.

## Outputs
Use [identity.json](identity.json) for terminal coordinates and fault coverage. Use [project.json](project.json) for file hashes and checks.

## Human check
Inspect H4 at X 3.70 mm, Y 71.90 mm. Locate the keepouts on In1 and In6. Confirm that no ground clearance area cuts a trace or allows a track to cross a slot.
