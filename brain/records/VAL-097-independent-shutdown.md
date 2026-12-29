---
id: VAL-097
type: validation
domain: cross-domain
status: documented
updated: 2026-12-27
---
# T06 independent shutdown

FB-509 and FB-511 extend [the previous study](VAL-095-leakage-and-screen-choke.md). FB-510 clarifies the [progress display](../../plans/renegade-working-prototype/progress.html). The [engineering report](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/index.html) and [checked results](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/evidence/summary.json) contain the design trial. Use the separate [controller](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/guard/index.html#upgrade), [rapid loss check](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/ride/index.html), [load and heat budget](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/ride/power.html) and [mounting comparison](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/guard/fit/index.html).

## Decision

Keep the grounded diversion path and the two current ranges. Monitor the reserve switch through its own return channel. Give the fast clear and the logic separate stored power. Delay the tighter current setting until charging ends. Use the revised input resistances from the load budget. Keep the older failed tests as controls.

## Open

Retain the [300 V blind transfer](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/index.html#open) and the combined loss of all three switching paths. Verify thermal limits, actual reference and timing errors, separation, the current sensors, capacitor charge, switch ratings, AC surge and the cabinet. The LRS-75-24 is a comparison only. Keep China sourcing, fabrication, power and purchase decisions open. No sealed board changes.
