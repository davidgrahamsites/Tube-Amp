---
id: VAL-102
type: validation
domain: cross-domain
status: documented
updated: 2026-12-28
---
# T05 effects loop design

## Decision
Sign T05 for design under FB-536 and FB-537. Keep the [Mable MATR0206](DEC-024-mable-return.md) and the existing loop position. See the [selected circuit](../../engineering/whole-amp/return-carrier/design-review/index.html) and [task list](../../plans/renegade-working-prototype/tasks.md#ordered-queue). The measured 1 kHz gain of 14.39× applies to the loose transformer under the recorded load. Its maximum clean output remains unknown.

## Evidence
The [send comparison](../../engineering/whole-amp/return-carrier/send-design/index.html) passed all 24 loaded cases. A unity gain pedal changed the modeled level by at most 0.08934 dB. The [return checks](../../engineering/whole-amp/return-carrier/design-review/evidence/checks.json) cover 151 pin assignments, the sampled tone response, two overload recoveries and four stress cases. The selected settings stayed within 0.228 dB of the reference at 80 Hz, 1 kHz and 5 kHz. Keep the 10 kHz and 20 kHz results with the model.

The [shutdown clamp](../../engineering/whole-amp/return-carrier/design-review/evidence/guard.json) passed 64 modeled cases. The [optical drive](../../engineering/whole-amp/return-carrier/design-ratings/index.html) passed 42 single resistor opens. These results concern the design. Physical mute timing remains unmeasured.

## Remaining work
The [combined supply calculation](../../engineering/whole-amp/return-carrier/design-review/evidence/design.json) gives 96.319 mA for play. T06 must handle a U10 bypass fault of 119.616 mA against the 98.600 mA steady limit. Check supply ramps, hot leakage and restart with charged capacitors. Hold purchasing, fabrication and power. Use the [334-position schedule](../../engineering/whole-amp/return-carrier/design-review/evidence/driver.csv) for the next drawing revision. Keep the Mable MATR0206. Carry the 43 added positions into T13 schematic capture and T14 layout. Inspect the two mute paths at T17. Measure both closure times at T18. The native boards are unchanged. Check the [current count](../../plans/renegade-working-prototype/progress.html#T05) against the signed rows.
