# T05 low-voltage return carrier

**T05 design signed · December 28, 2026 · FB-537.** Use the [selected circuit](design-review/index.html) and [driver schedule](design-review/evidence/driver.csv). Keep the Mable MATR0206. Carry the 43 added positions into T13 schematic capture and T14 layout. Inspect the two mute paths at T17. Measure both closure times at T18. T06 must handle a U10 bypass fault of 119.616 mA against the 98.600 mA steady limit. Check supply ramps, hot leakage and restart with charged capacitors. Hold purchasing, fabrication and power. The K board is the unchanged development reference.

Use [the loaded K study](playing-level/CONTEXT.md) for FB-469. Keep the capacitor groups adjustable until loaded behavior is known.

The carrier designer owns the separate low-voltage development board. The three B1 amplifier boards remain in [their own project](../revision-b-layout/index.html). The cabinet and the owner's current tests do not change.

## Inputs
Read [the one-stage return](../revision-b/return.html), [the fitted 6.5 µH trial](../revision-b/choke-fit.html), [the leg screen](../revision-b/match.html) and [the bridge pin conflict](../revision-b/return-parts/index.html#bootstrap). Use the China sourcing records. Read the TI drawings before the pin table.

## Process
Keep the input at the JM906 interface. End the board at the floating low-winding pair. Exclude the high winding, JM907, installed protection, amplifier supplies and mains. Use a separate 15 V bench boundary. Keep the control inputs local. Follow [the design contract](design/CONTEXT.md) and [review procedure](proof/CONTEXT.md).

## Outputs
Use [T05-K](revision-k/CONTEXT.md) for the next U1B model review. Compare the [feedback response](feedback-response/index.html) and [C148 lands](c148-review/index.html) with H. Keep earlier revisions as separate controls.

See [the U2 field study](switch-coupling/CONTEXT.md) for FB-480. Keep its separate meshes and port conditions with the study.

Issue the [native design](board/CONTEXT.md) and [proof records](evidence/CONTEXT.md) separately. Do not order, fabricate, connect or power this development board.

## Human check
Follow the positive and negative bridge pins to the low winding. Confirm no return wire goes to either output. Find the normally open control contacts. Read the hold status before using the files.

## Native copper

Compare [the 70 µm local pad test](pad-heat/foil.html), [the three-terminal output response](evidence/junctions.json) and [the other native nets](current/CONTEXT.md). Check the exact foil and opening before using a thermal number.

## Separate T05-B candidate

Use [the original layout viewer](index.html) for T05-A. Read [the revised contract](revision-b/CONTEXT.md), [control study](../revision-b/control-loss/index.html) and [thermal inputs](heat-inputs/index.html) before checking T05-B. Run revision-b/seal_b.py with --check. The issued native files and control conditions differ. Do not combine their receipts.

## Paired board readers

Inspect [T05-A heat](heat.html), the revised [T05-B native board](candidate.html) and the [B calculation](revision-b/analysis/CONTEXT.md). Review the [three optional control changes](../revision-b/control-margin/index.html) separately.

## PTFR mounting change

Compare [B at 15 V](heat-b.html) and [the C pad correction](pads.html). Keep all three review boards separate. The B and C control networks have the same values. Use the [control power review](../revision-b/control-ratings/index.html) for the proposed stronger pulls.

## Matched local rail

Compare the [C heat map](heat-c.html) with [the high supply cases](rail-heat.html). Preserve the electrical input assumptions in [the current study](../revision-b/rail-drive/index.html).

## Installed timing capacitors

Follow [the electrical contract](timing/CONTEXT.md) and [the T05-C calculator](timing.html). The 784 pF reference belongs to the electrical model. Read the physical capacitor banks separately. Preserve the original carrier evidence and the owner's test setup.

## T05-D resistance study

Use the [mainland grades](resistor-grade/CONTEXT.md) and [separate D study](revision-d/CONTEXT.md). Keep the single R5 at 5.49 kΩ. Keep R6 at 10 kΩ. Read [the analysis](revision-d/analysis/CONTEXT.md) after checking the native seal.

## T05-E input path

Use the [hardware comparison](input-change.html) and [T05-E native contract](revision-e/CONTEXT.md). Keep the [D](heat-d.html) and [E](heat-e.html) loads paired. Run the separate [R17 stress](revision-e/analysis/CONTEXT.md) on the E lands only.
