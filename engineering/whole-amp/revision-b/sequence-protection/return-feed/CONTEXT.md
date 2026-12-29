# Effects-loop branch protection

The T06 integration owner checks the electrical boundary between J1102 and T05 J2. Keep the signed T05 sheets and the B1 boards unchanged. Treat this as a candidate change for T13 and T14.

## Inputs
Use the [T05 design](../../../return-carrier/design-review/index.html), [LED calculation](../../../return-carrier/design-ratings/index.html#led), [supply transitions](../../../return-carrier/revision-g/transitions/index.html) and the [cabinet wiring](../../../mechanical/compact/loom/CONTEXT.md). Read the existing fault, timing, interlock and current limits. Keep the China sourcing restriction.

## Process
Check the optical current before the parallel bank. Compare the largest steady current that could escape detection with the branch limit. Test the shutdown and restart rules separately. Include both supply losses and restored power. Check stored energy, supply rise and wire losses without using a live board.

## Outputs
Use index.html for the design review. Keep case files and aggregate checks in evidence. Preserve failed and unproved cases. Do not add counts to the physical test plan.

## Human check
Trace the J2 supply pair. Check the current path from U10 through the shunt and limiter. Inspect the mute path on a rejected start. Verify the selected parts, actual contacts, hot leakage, timing and restart lockout before use. Hold fabrication and power.
