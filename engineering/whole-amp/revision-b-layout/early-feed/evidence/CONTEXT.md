# Early feed controls

The layout owner records the initial routing and the solved guard comparison here.

## Inputs
Use the [layout procedure](../CONTEXT.md), the original Power projects and the named part drawings.

## Process
Keep the pin comparison and export checks tied to their individual designs. Compare lead spacing, slot centers and actual copper. Keep the model distinct from a measured part.

## Outputs
Use [the common filter schematic](filter.svg), [first pin receipt](identity.json), [first slot project](project.json) and [mounting revision](slot/CONTEXT.md). See [the integrated design](../../board-set/CONTEXT.md) for current copper.

## Human check
Compare both R17 leads with the package coating ends. Confirm H4 and R552 refer to the same layout stage. Do not copy an old support position to the current tray.
