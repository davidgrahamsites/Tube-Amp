# U6 source records

## Inputs
Use the signed files and matching model rows listed by the [supply module](../CONTEXT.md).

## Process
Rebuild the demand and input checks. Match every digest before reusing a circuit solution. Repeat with the check option. Keep inactive channel assumptions explicit.

## Outputs
[Current bounds](demands.json) list the largest extra J2 load in each group. No file authorizes fabrication or power.

## Human check
Recover the current in one maximum row from the original CSV. Recheck the difference from 59.600421 mA and the next higher whole milliampere.
