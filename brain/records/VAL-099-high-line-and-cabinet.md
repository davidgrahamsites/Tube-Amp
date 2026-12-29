---
id: VAL-099
type: validation
domain: cross-domain
status: proposed
updated: 2026-12-28
---
# T06 high-line startup and the 383 mm cabinet

FB-514 continues [VAL-098](VAL-098-current-response.md). Preserve the electric Revision B1 build and the fixed Mable cabinet. Keep the received tank, original six-tube function and the proposed 10-inch speaker in the first comparison. Keep both mains settings.

## Board and harness trials · December 28, 2026

FB-553 and FB-554. See [VAL-103](VAL-103-gerberfiles.md), the [assembly](../../engineering/whole-amp/revision-b-layout/assembly/index.html), [fit review](../../engineering/whole-amp/revision-b-layout/assembly/fit.html), [fabrication checks](../../engineering/whole-amp/revision-b-layout/assembly/print.html) and [harness](../../engineering/whole-amp/revision-b-layout/assembly/harness.html). Read the seven projects as four proposed boards, two earlier revisions and one development carrier. The 436 P1 positions keep the external R605 off the reverb board. J902 has wider copper and the original hole centers. Preserve the unconfirmed lead, connector and thermal limits. The T05 integration and revised cabinet routing remain open.

FB-549 through FB-552. Use the [board gallery](../../engineering/whole-amp/revision-b-layout/assembly/view/gallery.html), [chassis parts](../../engineering/whole-amp/revision-b-layout/assembly/view/hardware.html) and [wiring comparison](../../engineering/whole-amp/revision-b-layout/assembly/evidence/routes.csv). Preserve the rejected geometry for comparison only. The [identity check](../../engineering/whole-amp/revision-b-layout/assembly/evidence/direct_identity.json) traces all 30 control terminals. The [KiCad checks](../../engineering/whole-amp/revision-b-layout/assembly/evidence/drc.json) cover seven KiCad files, including the [Power trial](../../engineering/whole-amp/revision-b-layout/assembly/evidence/power_fit.json). These studies give no new T06, T09 or fabrication credit.

## Wiring withdrawn · December 28, 2026

FB-544 through FB-548. The owner rejected the [154-path study](../../engineering/whole-amp/mechanical/compact/loom/index.html#decision) and any layout with similar assembly complexity. Retain these paths for historical comparison only. Preserve the three boards as the starting point. Keep the startup tests and their limitations. Recheck electrical and mechanical results affected by any new conductors or placements.

## Task card

Integration owns the model, fit and report. Luna owns the journal narrative. Reuse the accepted shutdown tests and the 14 s cold start. Reproduce both high-line settings with the delayed test pulses. Check the two low-line controls and retain the numerical failures. Check the fixed shell with the [fit register](../../engineering/whole-amp/mechanical/fit-register.json), current boards, transformers, AC branch, clearances and service access. Rework internal arrangements before changing requirements. Allow several rounds of simulation and 3D review.

## Human check

Confirm the shell datums, actual parts, safe electrical operation, isolation, temperature, vibration and tool access on hardware. A simulation or dimensional trial cannot authorize drilling, purchasing, fabrication or power.

## T06 checkpoint

Use [the new reference](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/index.html) for the four starts. The [24-result check](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/evidence/summary.json) includes four baseline runs, six time refinements, four port controls, six original-circuit comparisons and four alternate windings. Fresh solves matched both high-line results, a 242 V solver control and a 132 V winding swap. Keep 26 additional numerical stops and two timeouts out of the pass count. The [extended trial](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/index.html#train) also passed 2,016 pulse and return pairs over 20.16 ms at the end of four full starts. The shutdown check still covers 626 rows. This closes only the two stopped startup simulations. It does not qualify a physical switch, the choke pulse current or the power system.

## Cabinet checkpoint

Use the [initial layout](../../engineering/whole-amp/mechanical/compact/layout.json) and [two protected trunk curves](../../engineering/whole-amp/mechanical/compact/trunks.json). The layout keeps the 383 mm height and limits full depth to 155 mm. It reserves both main holders and a separate auxiliary holder. Hold a 14 mm height limit on the unselected heater controller. The earlier 10-inch concept remains separate. The compact comparison uses a stepped ring and the 8 Ω FaitalPRO 8FE200 profile. Select no speaker or supplier from this fit study.

The rigid and unplugged checks pass. The output transformer clears the tank by just 6 mm. The DC pair crosses above the tank. Check hum, vibration, insulation and temperature with the system assembled. The routed spaces are not end-to-end wire designs. Do not approve the chassis, order, boards or power.

## Choke and layout checkpoint

Start with the [drawing replay](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/choke/CONTEXT.md). Keep the original line tests for comparison. Use 8 H and 77.05 Ω at the drawing limits. All 20 runs with the original charge path exceeded the 150 mA DC reference. The new series step reduced the peak in 20 simulations. Keep the early and welded cases separate. A later check alone cannot catch either fault before its first peak. Keep the new step out of released hardware.

The next model has 62 groups and 103 component spaces. It includes all 13 rear entries, the top lamp and R605. The B1 parts count records uses and unresolved locations. Resolve each charging part and verify the wiring before accepting the assembly.

## Layout and timing comparison

Read the [fit report](../../engineering/whole-amp/mechanical/compact/index.html), [3D view](../../engineering/whole-amp/mechanical/compact/view/index.html) and [L1 comparison](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/choke/index.html). Keep the 70 groups and 111 allowances separate from hardware signoff. The 8-inch profile clears the stated tests. The Jensen 10-inch comparison has 31 conflicts in the same placement. Carry the speaker tradeoff, heater control, restraint, wiring and air path forward. Keep the original driver decision open.

Reject the 400 and 800 ms settings. Check [the two 10 s interruptions](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/choke/entry/settle/evidence/comparison.json). All 20 full 14 s timing replays passed with the 1.10, 3.00 and 3.40 s commands. The 192 passive runs retained two sets of comparison failures. The current screen cannot prove the state of a contact before applying power. No board or physical approval follows.

## Loaded starts and wiring · December 28, 2026

FB-521 extends the pre-start model. Require fresh readings on both channels. Check the 14 s startup with both dividers connected. Include the protective bonds and every identified harness in the cabinet comparison. Keep body fit, wire space, actual terminations and physical verification separate.

Reject the alternating test. Sixteen old records from two starts earlier passed after the labels changed. The [request test](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/choke/entry/window/proof/evidence/request-checks.json) blocked 936 stale trials. It used 70 windows and a retained request number. A complete rollback of all memory and both observed waveforms remains open. The [loaded replay](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/choke/entry/window/proof/evidence/loaded-review.json) passed 20 starts and 320 mixed readings. The [live start replay](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/choke/entry/window/proof/index.html#permit) checked both input paths at 33.100 ms before allowing T1 at 33.500 ms. All 336 expected blocks kept T1 at zero. The 16 valid controls started. All 20 cases then passed with the full 14 s load, including 132 and 242 V. The 1,400 windows and 320 mixed readings belong to those same cases. Retain the unresolved common rollback and physical sensing limits.

Use the [heater and earth trials](../../engineering/whole-amp/mechanical/compact/index.html#wires) with the [contact assignments](../../engineering/whole-amp/mechanical/compact/loom/evidence/branches.json). Preserve the three H sections. Move the T1 exit from Y 118 to 117. The added 1 mm covers the whole bundle under the assigned wire motion. Leave real connections and cooling open.

Test T1 permission at 33.100 ms. The [short switch checks](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/choke/entry/window/proof/index.html#permit) started the 16 controls. They blocked all 336 faults through 66 ms. The [scheduled pretest and loaded starts](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/choke/entry/window/proof/index.html#loaded) passed all 20 cases. The lowest mixed margin after the allowance was 0.87443 V. Full permission tests passed 20/20 through 14.0335 s. The lowest mixed reserve after the allowance was 0.87908 V. Check the detector, converters, request storage and power controls on hardware before release.

Track [the T05 update](VAL-102-effects-loop-design.md). Assign separate paths to the two rails and T05 J2. The direct trial with all three cables on J1102 failed. Keep a split clear of the negative rail for J2.

## Wiring and effects supply checkpoint

Use [the cable study](../../engineering/whole-amp/mechanical/compact/loom/index.html) and [wire view](../../engineering/whole-amp/mechanical/compact/loom/view/index.html). Revised AC bends removed the two movement-envelope overlaps. Keep the 144 base flexible runs, eight fixed runs and two local 12.6 V heater pairs. All 154 paths passed the geometric comparison. Check the 640 closer jacket pairs separately. The minimum remaining body gap is 0.027 mm at monitorA and the speaker. Keep DC1 and DC2 on one support. Leave socket clocking, crimps, heat, insulation, cable restraint and complete physical fit open.

Use the [separate J2 proposal](../../engineering/whole-amp/revision-b/sequence-protection/return-feed/index.html) for T06. The live supply must settle before the 500 ms wait. Ten timing capacitors tolerate two opens in the current model. Three opens fail. A 100 µs response and a 1 kΩ clamp each fail the U10 fault check. The 293.355 mm proposed route leaves 39.93 mV in the loss calculation. Verify the detector, cutoff delay, independence, isolation and rapid restoration on the actual design. No signed T05 board change or purchase follows.

Read the [design narrative](../../docs/design-journal/chapters/bottom-power-packaging.html#fb521-wiring) and [worked calculations](../../docs/design-journal/calculations/current-power-packaging.html#fb521-wiring). Use the linked engineering modules for the inputs and calculation replays.
