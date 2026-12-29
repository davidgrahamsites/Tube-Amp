# Direct J1107 to C29 return

The Power layout owner compares the long route around JP025 with a path below its pads. Keep the signed film set intact.

## Inputs
Use the [film assembly](../film-fit/index.html), the current KiCad constraints, J1107.1 and C29.2. Compare with the [first ground repair](../ground-return/CONTEXT.md) and [wider divider](../ladder-spacing/CONTEXT.md).

## Process
Move both bleed strings and their copper as a unit where possible. Recheck all air, surface and edge requirements. Only remove a routed cut if the new surface path provides the required separation. Read back the refilled board. Compare electrical loss and heat before selecting a drawing.

## Outputs
Keep [test receipts](evidence/CONTEXT.md) with this module. Temporary trial boards stay in the model cache.

## Human check
Follow the full return from the J1107 ground pad to C29.2. Inspect the nearest JP025 slot, D511 cathode, R501 lead and the gap between bleed strings. Check both the rear wire exit and access to the screw terminals.
