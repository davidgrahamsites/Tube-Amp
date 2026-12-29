# Power ladder spacing

The Power layout owner studies R520 through R543. Retain the film positions and the verified ground correction. Keep alternate spacings separate from signed drawings.

## Inputs
Use the [return route](../ground-return/CONTEXT.md), the [film bank fit](../film-fit/CONTEXT.md) and the matched thermal cases. Preserve 24 resistor values, the heater reference and all plugs.

## Process
Adjust only the three resistor rows, their local copper and the corresponding isolation slots and reliefs. Keep the 123 mm outside edge and H6 fixed. Use the same KiCad rules and heat sources. Compare the same electrical and cooling conditions before choosing a route.

## Outputs
Save [geometry and heat receipts](evidence/CONTEXT.md). Keep intermediate PCB files in the model cache.

## Human check
Check the nearest resistor to H6. Check the last pad and body against the rear edge. Verify assembly access to the rear connector row. Compare both inner and outer resistor rows on both thermal grids.
