# Loose transformer test record

## Inputs

FB-376, FB-378 and FB-379. Start with the loose Mable effects return transformer. The owner has the Rigol DG1022 signal generator, Siglent SDS1062CM and a multimeter. The amplifier is unbuilt. The owner assembled the separate test load (FB-435). The first resistance check indicated 49.7–49.8 kΩ (FB-437). Keep capacitance and tolerance checks separate. Check the terminal labels. Keep the Rigol setup separate from the battery source drawing and the direct BNC sweep. Never connect the two winding returns through grounded instruments. Use the resistance readings and load limits below for the loaded result.

FB-338 and FB-339. Read the [MATR0206 worksheet](../../component-selection/current-build/1608a-bench-parts.html#mable-readings),
[one-probe guide](../../component-selection/current-build/mable-probe/index.html),
[powered limits](../../component-selection/current-build/1608a-bench-parts.html#powered-mixer-load)
and [mute checks](../../../docs/engineering-reader/prototype-checks.html#ready-loss).
Use the operator's readings and optional, explicitly captured USB frames.

## First Rigol setup · FB-379

The operator identifies the loose MATR0206 terminals and leads. The bench owner checks the two resistances and the loaded 1 kHz ratio. Allow one short session after identifying the leads. Keep the meter check separate from any generator run. The earlier [tank readings](../../../brain/catalog/FEEDBACK.md#fb-045--reported-measurement) and [direct cable runs](../setup.html#sweep) do not measure this transformer. The [supplier values](../../component-selection/current-build/mable-supplier-2026-12-07.json) cover P1–P2 and 0–8, with no half-winding readings.

Before changing the hookup, end automatic runs and verify both outputs off. Check the actual clip lead and probe count. The [DG1022](https://innovationzone.fyp.uconn.edu/wp-content/uploads/sites/1934/2016/10/DG1022_UserGuide_EN-waveform_generator.pdf#page=4) and scope stay grounded. The battery hookup cannot be used as drawn with the Rigol. For the low-level test, keep all ground clips at 0. Plan to measure P–B with [two matched probes and channel subtraction](https://www.tek.com/en/support/faqs/how-can-i-make-differential-measurement-passive-probes) after confirming the hardware. Never put a ground clip on B. Record any unloaded check separately. Only the loaded input, output and repeat input support the gain decision.

## Process

FB-445. Leave the confirmed physical USB connections in place. Check instrument availability from the Mac. Do not ask again whether the cables are connected. Always distinguish the USB status from the output state.

FB-443. The [load photo](../../component-selection/evidence/mable-2026-12-26-load-soldered.jpg) shows KNSCHA 272J2000V MMKP82. Use the photograph for the marking and preserve FB-419 as the earlier transcription. Check the [low winding photo](../../component-selection/evidence/mable-2026-12-26-low-side.jpg) with the label upright. Left is 0, center is 4 Ω and right is 8 Ω. Keep 4 Ω free for the 8 Ω input check. No connection or output state is established by the photos.

FB-442. The assembled load indicated a steady 49.7 kΩ after soldering. Retain this result separately from the earlier resistor pair and wrapped assembly. The two resistance checks agree. Inspect the finished load before connection. Capacitance remains unverified.

FB-439 and FB-440. The owner used a cigarette torch lighter at the end after the initial reading. The owner kept the flame away from the capacitor. Keep it disconnected while it cools. Check the capacitor case, lead seals and resistor coatings for damage. If a component body was in the flame or shows damage, set this assembly aside. A spare 2.59 nF sample and fresh resistors are available for a solderless trial. No further flame work. See [KEMET film capacitor soldering guidance](https://content.kemet.com/datasheets/KEM_F3031_PHE429.pdf#page=6) for the heat risk. The marking is legible in the later photograph. The exact order code is unconfirmed. A resistance reading cannot verify its capacitance.

FB-438. Keep the 49.7–49.8 kΩ contact check if the wraps hold firmly. One display count alone does not indicate a bad joint. After reworking a joint, check the cooled load once for an open resistor path or a short.

FB-433 replaces FB-385. Group related steps and measurements in one message. Ask for one reply when the hookup or readings determine the next step.

The Scope Link owner implements an offline worksheet in one app revision.
BenchRun stores the readings. ReadingBounds checks the full resistance intervals
and both loads. Reject missing, overlapping or touching winding ranges. Test
input drift and report the gain range with reading errors. Retain the raw
ratios separately. Keep saved readings from older drafts accessible for export.
Use each absolute error in the displayed unit. Include resolution and contact
variation. Verify probe loading and polarity separately.
The store keeps one local draft. The report formats the readings and attachments
on request. The window owns the form. The session owns the USB evidence.
The worksheet never sends a panel action or plays a tone.

## Outputs

One editable draft. The user can copy a text report or save a record with
attachments. No measurement is inferred from a USB byte code or an example.

## Human check

On a separate practice record compare the same steady sine in RMS and peak to peak.
Verify the result labels and copied values. Clear practice entries before measuring.
Check the actual transformer markings, load and grounding before taking data.
Keep full drive on hold. A worksheet cannot establish hardware sign-off.
