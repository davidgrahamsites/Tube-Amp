---
id: VAL-095
type: validation
domain: cross-domain
status: documented
updated: 2026-12-27
---
# T06 leakage, shutdown and screen choke

## Decision

FB-501 follows [the earlier cutoff](VAL-094-supervisor-and-series-cutoff.md). Use the [revised full feed](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/index.html), [replacement reset](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/index.html#replacement) and [independent cutoff](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/reserve/index.html) as design trials. Keep separate permission and power paths. Retain the 10 µs target for qualifying supply steps and the 150 µs whole-feed check. The added cutoff can trip before the supervisor responds.

## Evidence

The earlier feed missed seven deadlines in 84 cases. The revised model met all 84. The largest absolute feed current after the deadline was 51.274 µA. The same case that ended only 38.5 nA below the limit now ends about 50.97 µA below it. This reduction includes a third switch with its own 50 µA leakage assumption. Read the [replay summary](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/evidence/summary.json), [decisions](../../docs/design-journal/chapters/bottom-power-packaging.html#fb501-leakage) and [calculations](../../docs/design-journal/calculations/current-power-packaging.html#fb501-leakage).

## Screen choke

FB-502 applies to L1 and the signal filters. Use the [winding comparison](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/index.html#choke) and [L1 sourcing record](../../engineering/component-selection/coverage.json). Require documented insulation and low loss. The 8 H, 60 Ω trial reduces copper loss and increases the peak at turn-on. Check transient current and saturation. Keep the Hammond 193D as the reference. Source any actual replacement in China.

## Hold

Common shutdown failures, inadequate current indication at low voltage, excess leakage, rapid loss of control power, energy transfer, independent supply capacity and device ratings remain open. The healthy control margin is only 1.751 mV after the noise allowance. Keep both sealed boards unchanged. No component, board, hardware or power-on approval.
