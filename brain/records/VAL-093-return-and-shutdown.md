---
id: VAL-093
type: validation
domain: cross-domain
status: documented
updated: 2026-12-27
---
# Return margin, preamp shutdown and Mable evidence

## Scope
FB-487 follows [the recovered simulations](VAL-090-simulation-recovery.md). Use 20 kHz as the upper audio frequency. Keep the electrical switching frequency separate. FB-488 calls for checking the other project chats during active work. Read the linked evidence before adopting another chat’s result. Leave instrument control with the bench chat.

## T05
Use the [gain and filter comparison](../../engineering/whole-amp/return-carrier/playing-level/reserve/index.html). Keep C6 and C9 adjustable. Retain the B1 and K boards as controls. A smaller capacitance can fix one end of the return window and lose the other. Check the installed transformer before selecting gain parts or filter values.

## T06
Use the [independent receiver](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/independent/index.html) and [paired pickup study](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/sense-audit/index.html) for further circuit work. Carry two pickups into the next trial. Retain the current veto, pulse monitor and loss-of-bias latch. Budget a separate supply branch. The failed controls expose a common gate shunt failure and inadequate timing with a late supervisor. Keep operation on hold.

## Bench and layout
FB-490 asks why the percentage stayed fixed. The [updated plan](../../plans/renegade-working-prototype/progress.html#mable-progress) separates loaded gain and both mute timings. One of those three measurements has evidence. The [five-frequency test](../../engineering/scope-link/evidence/2026-12-27-mable/five-tones/index.html) checks drive on a loose transformer. The [20 kHz sections](../../engineering/whole-amp/return-carrier/switch-coupling/sections/index.html) do not settle pickup. Neither result qualifies the complete return or the amplifier. Keep 4 of 18 tasks signed off. T05 and T14 stay active. Twelve tasks remain through the purchase and fabrication decision.

## Current fit and fault decision
Use the [35 matched drive points](../../engineering/scope-link/evidence/2026-12-27-mable/matched-input/index.html) with the [travel limits](../../engineering/whole-amp/return-carrier/playing-level/reserve/evidence/travel.json). Keep this sample for development. Retain R909 at 5.76 kΩ and RV901 at 5 kΩ. The original 25 ppm/°C grade missed by 78.92 mV. Use ±0.1% and 10 ppm/°C or better for R909, R910 and R911. Keep the earlier codes at zero approved quantity. The narrower travel of 6.04 and 6.19 kΩ makes those values conditional. No change to the sealed Main or K geometry.

Use the [second shunt model](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/independent/twin/index.html) for the next T06 review. The provisional seven-resistor case left just 0.115 µs. Seek a supervisor delay of 90 µs or less for the next design. Verify the independent receiver supply, the whole port current and a separate response to continued refresh. The common refresh fault still defeats both shunts. No hardware approval.

## Verification
The 36 ms upper-end comparison left 141.48 mV at 780 pF and 27.53 mV at 779.4 pF. Retain 780 pF as the original model target only. The separate 743 pF model needs a different turns ratio. Read the [journal](../../docs/design-journal/chapters/bottom-power-packaging.html#fb487-reserve) and [derivations](../../docs/design-journal/calculations/current-power-packaging.html#fb487-reserve). Record actual gain, switch timing and part ratings before sign-off.
