# T05 KiCad design

The carrier designer owns these native files. Keep edits here until the generator and pin checks have been reconciled.

## Inputs
Use [the design source](../design/CONTEXT.md) and the project-local libraries. Use KiCad 10. Leave the three amplifier boards alone.

## Process
Open the project and the entire hierarchy. Follow sheet names in order. Check the local footprint table, rules and planes. Save any review finding before regenerating.

## Outputs
Keep one active project with its matching board, hierarchy and libraries. This is a low-voltage study only. The loose transformer, high winding and amplifier are outside the board.

## Human check
Read every terminal from the component side. Compare J1 with JM906 and J3 with both separate LC legs. Keep the build, connection and power holds.
