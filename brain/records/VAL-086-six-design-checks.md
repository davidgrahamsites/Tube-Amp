---
id: VAL-086
type: validation
domain: cross-domain
status: documented
updated: 2026-12-26
---
# Six electrical checks after the audio review

**December 27 update.** [FB-464](VAL-087-u1b-board.md) closes the three footprint warnings on H. Keep the earlier overlay results below as history.

## Scope
FB-460 follows FB-455 through FB-459. Read the [engineering report](../../engineering/circuit-workflow/six-checks.html) and [journal](../../docs/design-journal/chapters/six-design-checks.html). The B1 electric amplifier and the separate T05-G study retain their original boards. All results below come from calculations or simulations.

## Changes and checks
1. Apply the [U1B network](../../engineering/whole-amp/return-carrier/feedback-trial/index.html) to the next layout trial. Keep EQMID at pin 7. All 799 pins matched. The three new footprints remain open. Review the [step response and tolerance cases](../../engineering/whole-amp/return-carrier/stability-review/index.html) before accepting the change.
2. Carry a 100 °C C26 case ceiling into the [supply review](../../engineering/whole-amp/revision-b/supply-start-review/index.html). The 485.85 V case exceeds the 105 °C rating. The [85 heat cases](../../engineering/circuit-workflow/evidence/c26-screen.json) cover pads only. Keep restart locked out and reset both precharge bypasses. Hold converter operation after a loss of supply.
3. Retain the direct ground path. The [0.10 mm comparison](../../engineering/whole-amp/revision-b-layout/bias-transfer/evidence/transfer.json) gives 3.586 µΩ of transfer and 4.799 µV peak at the bias pads. Keep the [wider-feed capacitor references](../../engineering/whole-amp/revision-b-layout/bias-transfer/evidence/capacitors.json) separate from actual cathode wiring.
4. Use the [impedance loss calculation](../../engineering/whole-amp/return-carrier/ac-loss/evidence/loss.json) in the choke budget. Deduct modeled excess from the earlier allowance. Verify large-signal loss separately.
5. Retain the [two channel distortion intervals](../../engineering/whole-amp/revision-b/distortion-review/index.html) and all three 1% crossings per channel. Keep the present bias and feedback. No power rating follows.
6. Keep R4 at 100 kΩ. The [seven Clean fixtures](../../engineering/whole-amp/revision-b/plate-noise/evidence/noise.json) do not supply an actual resistor noise index.

## Open checks
Verify the new package choices, copper, startup, step response and noise. Check the real high-voltage winding and C26 surface. Preserve the independent cathode sensors. Physical testing and all release decisions remain open.
