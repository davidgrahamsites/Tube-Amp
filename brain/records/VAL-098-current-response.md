---
id: VAL-098
type: validation
domain: cross-domain
status: documented
updated: 2026-12-27
---
# T06 current response and supply installation

FB-512 and FB-513 continue [the previous work](VAL-097-independent-shutdown.md). Use the [HTML report](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/index.html), [checked results](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/evidence/summary.json) and [task progress](../../plans/renegade-working-prototype/progress.html#T06).

## Decision

Carry the proportional response check, bypass proof, independent missing-window timers and delayed pilot power into the next power design trial. Keep the earlier voltage and current protection. The 300 V transfer now clears. All 626 final simulated rows passed. See the [warm and cold qualifications](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/index.html#warm). Do not count reruns as additional physical evidence.

## Supply

Use the [horizontal fit](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/guard/fit/placement/index.html) and [speaker conflict](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/guard/fit/placement/tray/index.html) in the enclosure review. Retain the existing cabinet and 10-inch speaker pending actual measurements. Check the [split fuse](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/ride/surge/index.html), [interruption](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/ride/surge/inhibit/index.html) and [separate startup supplies](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/ride/surge/inhibit/pilot/index.html) together. The last model reduces the auxiliary comparison to 28.5 A²s. Block automatic rearming. Verify thermal cutoffs and source fault coordination. The delayed burst finished at 108 and 198 V. At 132 and 242 V the active startup simulation stopped early. Ten separate peak-voltage checks passed. Changing the switch curve, solver tolerances and integration order produced no additional accepted results. All first-order controls stopped near 7.00217 s before the pulse train. The four gate-drive comparisons also stopped early. Keep all 16 controls excluded.

## Hold

Keep T06 open. Retain the shorted-path and multiple-fault counterexamples. Verify the isolated injection disconnect, sampling noise, hold power, switching stress, cabinet, temperature and mains protection. China catalog references are leads only. No boards, cabinet, parts orders or release permissions changed.
