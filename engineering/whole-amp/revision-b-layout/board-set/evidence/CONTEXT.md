# Board set receipts

Board integration owns the checks. Keep this directory free of native project copies.

## Inputs
Read the [creation procedure](../CONTEXT.md) and the [review set](../../boards-review/CONTEXT.md).

## Process
Read the Power netlist twice. Challenge the pin map with 23 intentional errors. Compare project hashes before and after native ERC and DRC. Include all enabled severities.

## Outputs
Read [the Power pin comparison](identity.json) and [all 110 native file hashes](project.json). The latter includes the inherited schematic checks and the board results.

## Human check
Confirm 26 Power sheets, 19 Main sheets and 10 Reverb sheets. Check the 0.40 mm In3 neck and the shared library links. No manufacturing decision follows.
