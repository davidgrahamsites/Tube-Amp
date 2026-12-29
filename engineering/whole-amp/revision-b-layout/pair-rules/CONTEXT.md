# Surface spacing precedence

The PCB rules owner checks the active review copper in isolated KiCad projects.

## Inputs
Use the [pair model](../../revision-b/rules/spacing.py), [rule writer](../native/rules.py) and the three native boards named by priority.py.

## Process
Run priority.py with the kicad-cli path followed by power, main and reverb. Repeat with --check. Keep the board files read only. Compare the winning surface rule for every level pair against the model. Keep the original settings and include every warning.

## Outputs
Read the [findings](evidence/CONTEXT.md). A result covers the named CAD files only. It cannot qualify hardware or insulation.

## Human check
Inspect a plate and elevation pair. Verify that the 8 mm surface rule takes priority over the two class rules. Check clearance through air separately.
