# New probe check · December 26, 2026
Owner: T05 bench operator. FB-426, FB-427 and FB-428.

## Inputs
Two new probes reported by the owner. Use the Siglent SDS1062CM front PROBE COMP signal for the selected probe. Keep the transformer and signal generator out of this test. Use [Scope Link](../../CONTEXT.md) 1.1 (20) and its [session](../../session/CONTEXT.md). Firmware 3.01.01.22. The owner makes physical connections and adjustments.

## Process
The offline checks passed, including 43 panel actions and seven menu previews. Scope Link window clicks failed before connection. Use the installed bench read screen command or the ScopeSession USB driver. Connect only to the Siglent. Inspect a fresh menu before sending an individual contextual key. Read the resulting display. This session used a temporary Swift caller of the existing driver. Record the native display at each decision. Save only measured frames. No app or firmware changes.

## Outputs
- [As found](ch1-as-found.png), 06:22:31 UTC. AUTOSET showed 1.00 kHz and 400 mV peak to peak before scale correction. Do not use this for probe calibration.
- [CH1 as found](ch1-probe-1x.png), 06:23:23 UTC. CH1, DC, 1×. Two individually checked F4 selections advanced through 5× to 10×.
- [CH1 before trim](ch1-before-trim.png), 06:24:34 UTC. DC, 10×, 1 V/div, 250 µs/div. The 1 kHz trace overshoots each transition and settles on the plateau. The scope menu reads 10×. Physical switch position requires the operator. No adjustment inferred.

### CH1 after trim · FB-429

[First capture](ch1-after-trim.png) at 06:47:38 UTC and [repeat capture](ch1-after-trim-repeat.png) at 06:47:40 UTC on December 26, 2026. Both read-only captures show 1 kHz, CH1 DC, 10×, 1 V/div and 250 µs/div. The plateaus are flat at this scale. The high and low excursions visible before adjustment have disappeared. PASS for visual compensation of probe 1 on CH1. Leave the trimmer in place. No amplitude calibration or transformer result. The second probe requires a separate check.

### CH2 before trim · FB-430

The owner confirmed the physical 10× switch. [The first screen](ch2-as-found.png) showed CH2 at 1×, 200 mV/div, 10 ms/div, DC coupling, and a trigger on CH1. The blue trace occupied too little time on the screen to judge the corners. Two individual F4 choices advanced the CH2 setting to 5× and then 10×. One voltage step set 1 V/div. Each of five horizontal steps had [separate readback](ch2-timebase.json). The [channel settings](ch2-vertical.png) show 10×, DC, coarse range, bandwidth limit off and 250 µs/div.

Hide the unused CH1 trace for this check. The trigger menu still showed CH1. Select CH2, rising edge, Auto, Set 50%. Exclude the [first frame](ch2-trigger-transition.png) taken during the adjustment at 06:53:52 UTC. [06:53:58 UTC](ch2-before-trim.png) and [06:54:00 UTC](ch2-before-trim-repeat.png) show a stable CH2 trigger at 1.68 V, 1.00000 kHz, 1 V/div and 250 µs/div. Both show a peak after the rising edge and a dip after the falling edge. The trimmer needs adjustment. No calibration or transformer gain result. No generator, audio or supply output commands.

### CH2 after trim · FB-431

The owner reported a physical adjustment. Two Scope Link reads on December 26 at [08:19:49 UTC](ch2-after-trim.png) and [08:19:51 UTC](ch2-after-trim-repeat.png) show flat high and low levels. The earlier edge overshoot and settling are no longer visible. The screen shows 1 kHz, 1 V/div and 250 µs/div with a rising CH2 trigger at 1.68 V. No panel setting or output was changed for these two reads. PASS for visual compensation of probe 2 on CH2. Keep both trimmers unchanged. The two individual checks do not establish the result of subtracting the two channels.

### Both probes on PROBE COMP · FB-432

[Open the comparison and calculation](pair.html). The owner put both tips on the same source and both clips on the same ground. Both switches were at 10×. [As found](pair-as-found.png), CH1 clipped at 100 mV/div. Set CH1 to 1 V/div and lower its display position. [Both traces](pair-aligned.png) then fit at 1 V/div and 250 µs/div. The vertical separation is intentional.

Three MEASURE screens per channel gave 3.04 V on CH1 and 3.12 V on CH2 between the flat levels. Peak to peak was 3.16 V and 3.20 V. The [six raw reads](pair-raw-summary.csv) were separate. Split each record at the midpoint of its extremes. The median high minus median low was 76 codes for CH1 and 78 for CH2 on every read. Use these codes only as a cross-check. No sample subtraction or raw voltage conversion.

The first [MATH menu](pair-math.png) showed 100 nV/div. The [second range](pair-math-wide.png) was 10 µV/div. Discard both off-screen plots. The [10 mV/div trace](pair-difference.png) shows a change in the difference at the edges. Its scale has no independent check for the 10× probe factor. Use MEASURE for the amplitude comparison. Keep both trimmers in place. The sine comparison and effects return gain remain open. No generator or supply commands.

### Both probes on the Rigol · FB-434

[Read the sine comparison](sine.html). The owner confirmed both probes on one output. Keep the transformer disconnected. Both probes used 10×, DC, 50 mV/div and 250 µs/div. Scope Link ran the Rigol DG1022 CH1 sine at 1 kHz, 200 mV peak to peak, 0 V offset and High Z. Confirm both outputs off after each run. Keep the Instek out of this test.

- [First run](sine-1-drive.jsonl) used full bandwidth. The [first record](sine-1-acquire.log) includes six rounds. The 1 kHz component was 2.25% higher on CH2. [Both outputs off](sine-1-after.jsonl) at 08:58:50 UTC.
- [Second run](sine-2-drive.jsonl) used the same bandwidth limit on [CH1](sineOneBW.png) and [CH2](sineTwoBW.png). The [second record](sine-2-acquire.log) includes six more rounds. CH2 read 2.20% higher. [Both outputs off](sine-2-after.jsonl) at 09:01:26 UTC.
- Keep both bandwidth limits on. Use the saved sine fits for the relative comparison. The frequency counter and peak readings picked up interference. The trace and raw records show three cycles in 3 ms. No phase or absolute calibration result. Do not use this ratio as a blanket correction for other ranges. Keep the probe trimmers unchanged.

### USB recovery · FB-444 and FB-445

The first Mac scan did not show either instrument. A later scan showed both on one USB hub. No cause established. The [readbacks](usb-recovered.jsonl) show both DG1022 channels off at 10:34:44 UTC and a 15,000-sample Siglent CH1 record at 10:34:45 UTC. The [screen](usb-recovered.png) followed at 10:34:48 UTC. The [return to local control](usb-local.log) confirmed both outputs off again. No output was started. These are communication checks only.

### Input hookup before loading · FB-446

The owner reported the loose transformer input hookup. [Readback](low-side-off.jsonl) showed both Rigol outputs off at 10:36:13 UTC. The [Siglent screen](low-side-before-drive.png) is an idle trace. The [local control log](low-side-local.log) shows a repeat OFF check and release. Do not infer contact, 1 kHz input, load attachment or gain from an idle trace.

## Human check
Use only the probe’s insulated adjustment tool. Check for flat plateaus after each corner. Stop if the tool binds. Compare a new display with the earlier frame before judging the result. This check does not qualify transformer gain or scope calibration.
