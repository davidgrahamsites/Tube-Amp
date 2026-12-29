# Loose effects return · December 27, 2026

## Inputs
FB-462. T05 owner and Scope Link. The owner reports the 49.7 kΩ parallel load with film capacitor across P1 and B+ on the loose Mable. See the [prior connection record](../2026-12-26-probes/CONTEXT.md) and [worksheet](../../../whole-amp/revision-b/loose.html). The winding selection and capacitor condition remain provisional.

## Process
Allow several minutes for the first input check. Use Rigol DG1022 CH1, 1 kHz sine, High Z and zero offset. Start at 200 mV peak to peak. Use Siglent CH1 at 8 Ω. Use terminal 0 for all instrument returns. Leave the second tip parked. Exclude the amplifier and Instek. Save each readback and confirm shutdown before any probe move.

## Outputs
The first stage covers the 8 Ω to 0 voltage under load. The later differential reading and repeat input require physical probe moves.

### First pilot · FB-462
The owner confirmed the CH1 probe tip on 8 Ω, both probe grounds on 0 and CH2 tip parked. The test used the loose transformer only. Both channels were on at 50 mV/div. CH1 was set to 10×, DC with the bandwidth limit on. The time base was 250 µs/div. The trigger and voltage measurement source were CH1.

- Compare [before](idle2.png), [with drive](pilot-repeat.png), [with voltage display](pilot-rmsC.png), [last driven frame](pilot-final.png) and [after](pilot-after.png). The yellow CH1 trace ran outside the display before and during the test. Neither channel showed the expected 1 kHz sine. Reject the displayed voltage. The [capture log](pilot-acquire.log) covers seven screen reads. No raw sample record was made on this run.
- See the [plan](pilot-plan.json) and [readback](pilot-drive.jsonl). Rigol CH1 reported 200 mV peak to peak, 1 kHz sine, High Z, 0 V offset. The drive ran from 00:38:26 to 00:38:56 UTC. The [separate query](pilot-after.jsonl) confirmed both outputs off at 00:38:58 UTC. The Rigol was returned to local control.
- No usable input level. No gain result. No fault assigned to the transformer. Check the CH1 tip against the red clip jaw at 8 Ω to separate probe contact from lug contact. Leave both grounds at 0 and leave the trial load in place. Repeat only after the owner has finished moving the tip. Keep the generator at 200 mV peak to peak until the input is clear.

### Loaded input retry · FB-472 · December 27, 2026

The owner confirmed the [pictured connection](../../../whole-amp/revision-b/loose.html#input-hookup) with CH2 unplugged. Retain the 49.7 kΩ parallel load on P1 and B+. The amplifier and Instek stayed out. Rigol CH1 used a [1 kHz sine, 200 mV peak to peak, High Z, zero offset](retry-plan.json). Siglent CH1 used 10×, DC, bandwidth limit on and 250 µs/div. The [idle trace at 50 mV/div](retry-idle-50.png) showed short spikes. One vertical range step gave [100 mV/div](retry-idle-100.png). Keep this range for the repeat input.

The [generator log](retry-drive.jsonl) shows CH1 on at 07:12:01.931 UTC and stopped at 07:12:32.185 UTC. The [independent query](retry-off.jsonl) confirmed both outputs off at 07:12:34.087 UTC. Local control resumed. Compare the [first](retry-on1.png) and [second](retry-on2.png) driven screens with the [final idle screen](retry-off.png). The sine disappeared after shutdown. Spikes persisted. Reject the automatic frequency counter and raw peak span.

- [Idle](retry-idle.jsonl) and [driven](retry-raw.jsonl) captures contain 15,000 samples each. Read retry-idle-CH1-1.csv through 3 and retry-on-CH1-1.csv through 4. No sample reached 0 or 255. At 250 µs/div, 12 divisions cover 3 ms. Bin 3 is 1 kHz. Remove the mean and multiply the bin magnitude by the square root of 2 divided by 15,000. The three idle amplitudes were 0.016, 0.007 and 0.017 RMS counts. The driven amplitudes were 13.911, 13.924, 13.926 and 13.947 RMS counts. Bin 3 dominated all four. The full spread divided by the mean was 0.265%. This describes repeatability only.
- Estimate voltage from the displayed scale. For each original 320 × 234 display, use columns 16–258 and rows 16–187, excluding the counter overlay. Keep yellow pixels with red above 165, green above 151 and blue below 94. Take the median row in columns containing 1–7 such pixels. Fit a sine and cosine with a 100-pixel period and a constant. Twice the fitted amplitude spanned 39.286 and 39.467 pixels. At 25 pixels/div and 100 mV/div, the screens give 157.1 and 157.9 mV peak to peak. The mean divided by twice the square root of 2 gives about 55.7 mV RMS for the sine. No absolute calibration or gain claim.
- Next use two 10× probes with both ground clips on 0. Put the CH1 tip on P1 and CH2 tip on B+. Check the two traces and their simultaneous difference. Repeat the input afterward. Switch both outputs off before moving leads.

### Rejected output run · FB-473 corrected by FB-474 · December 27, 2026

The owner clarified that CH1 stayed on 8 Ω. CH2 was on B+. Both probes were at 10× with both ground clips at 0. The first analysis assigned CH1 to P1 in error. Withdraw the 15.2× estimate. The saved screens and samples are unchanged. The results table now identifies the actual 8 Ω channel. The load stayed in place. Scope Link set [CH1](output-ch1-settings.png) and [CH2](output-idle.png) to 500 mV/div. Both displayed 10×, DC and bandwidth limit on. Use 250 µs/div. The [plan](output-plan.json) held the same 1 kHz sine at 200 mV peak to peak, High Z and 0 V offset. The [Rigol log](output-drive.jsonl) shows CH1 on at 07:28:46.043 UTC and stopped at 07:29:16.304 UTC. The [separate check](output-off.jsonl) confirmed both generator outputs off at 07:29:18.210 UTC. Local control resumed. The [trace after shutdown](output-off.png) lost the tone.

- [Paired displays](output-screens.log) are [1](output-center.png), [2](output-repeat.png), [3](output-pair3.png), [4](output-pair4.png), [5](output-pair5.png), [6](output-pair6.png), [7](output-pair7.png) and [8](output-pair8.png). Both traces fit the display. The 1 kHz period covers four divisions. The automatic frequency counter also responded to spikes. Use the Rigol readback and the trace period. The [four independent CH1 raw records](output-ch1.jsonl) peaked at bin 3 and had no rail hits. They do not provide a simultaneous CH2 waveform.
- Reproduce the [paired results](output-pairs.csv) from each original 320 × 234 screen. Use pixel columns 16 through 258 and rows 16 through 191. Yellow requires red above 160, green above 150 and blue below 94. Cyan requires red below 94, green above 149 and blue above 155. Keep the columns with 1 through 7 pixels of each color. Subtract the median yellow row from the median cyan row in each shared column. Convert at 0.5 V per 25 pixels. Fit a constant plus sine and cosine at 100 pixels per cycle. The constant absorbs display positions. Twice the length of the sine and cosine coefficient vector is peak to peak. Divide by twice the square root of two for the RMS of the 1 kHz component.
- The eight fits span 2.3931 to 2.3974 V peak to peak. The mean is 2.3951 V peak to peak, about 0.847 V RMS between 8 Ω and B+. Reject this value as a measurement of the load. Full spread divided by mean is 0.179%. Changing the pixel limit to 5 or 11 shifts the mean by less than 0.002 V peak to peak. This does not bound absolute voltage error. The earlier 50 mV/div pair comparison cannot calibrate this 500 mV/div setting. This is a display estimate of the fundamental. It excludes a claim of total RMS, phase or transformer sign-off.
- First measure the load with CH1 on P1 and CH2 on B+. Keep both ground clips on 0. Verify the new locations before applying the signal. Then repeat CH1 from 8 Ω to 0 at 100 mV/div with CH2 disconnected. Check drift and probe uncertainty before accepting gain.

### P1 to B+ output · FB-475 · December 27, 2026

The owner confirmed the [two-probe drawing](../../../whole-amp/revision-b/mable-output-clips.png). CH1 tip on P1. CH2 tip on B+. Both grounds at 0. Maintain the same 49.7 kΩ parallel load, 10× DC probes and bandwidth limit. Both vertical ranges were 500 mV/div. Horizontal was 250 µs/div. [Rigol CH1 log](p1-b-drive.jsonl) shows 1 kHz sine at 200 mV peak to peak, High Z, 0 V offset. On at 07:36:37.763 UTC. Off at 07:37:08.020 UTC. [Both outputs off](p1-b-off.jsonl) at 07:37:09.915 UTC.

Compare the [idle](p1-b-idle.png), [driven](p1-b-pair4.png) and [final](p1-b-off.png) displays. Apply the simultaneous column method above to the new [eight displays](p1-b-screens.log). See [results](p1-b-pairs.csv). The 1 kHz difference ranged from 2.28845 to 2.30678 V peak to peak. Mean 2.29639 V peak to peak or 0.81190 V RMS. Full spread divided by mean 0.798%. The [CH1 records](p1-b-ch1.jsonl) peak at 1 kHz. No rail hits. The counter also responds to spikes. Treat the result as a screen estimate. Keep the repeat input and error checks open.

### Stepped response · FB-476

Scope Link owns USB. The owner confirms the output setup remains in place and requests 20 Hz to 20 kHz with 1 kHz checks. Use the same small signal. Take paired screens at each output step. Verify shutdown before moving leads. After the owner changes to the input setup, match each frequency to its measured input. Check repeatability and reject clipped or stale frames. Allow several minutes per setup.

The [loaded output sweep](output-sweep/index.html) completed 33 steps. Scope Link recorded 99 screens. Only 95 had distinct pixel content. The 20 and 25 Hz steps supplied one distinct display each. Fit the simultaneous difference on each screen. Separate channel coherence checks flagged 33 frames at 20–250 Hz. Shared ripple can cancel in subtraction. Keep the low end provisional, especially 50 Hz. The 1 kHz checks gave 2.298, 2.290 and 2.295 V peak to peak. The last was 0.14% below the first. Both generator outputs read OFF at 07:48:04.130 UTC. The [input picture](../../../whole-amp/revision-b/mable-input-clips.png) shows the next hookup. Keep the load in place.

### Matched input · FB-477 · December 27, 2026

The owner confirmed CH2 removed and CH1 on 8 Ω with its return on 0. The 10× probe used 100 mV/div, DC and the bandwidth limit. The generator and parallel load stayed fixed. The [input log](input-sweep/readings.log) covers 31 frequencies and two 1 kHz checks. Both outputs read OFF at [08:03:19.124 UTC](input-sweep/independent.jsonl). The Rigol returned to local control.

Use the [paired report](input-sweep/index.html) and [data](input-sweep/paired-levels.csv). The opening, middle and closing 1 kHz gains were 14.540×, 14.560× and 14.517×. The middle check gave 157.28 mV peak to peak at the input and 2.290 V peak to peak at the load. Principal limits are screen resolution, probe changes and pickup. The 20 kHz input was 7.5 pixels high. Treat the apparent rise as provisional. Do not use the 55.6 mV RMS input for the 100 mV RMS acceptance worksheet.

### Input distortion and level tracking · FB-479 · December 27, 2026

See the [1 kHz record](input-levels/index.html). Use the same CH1 probe location as FB-477. The first capture after each change often held the last setting. Keep it separate. The three completed sequences contain 252 distinct accepted records. At 358 mVpp High Z, the input measured about 100 mV RMS. The H2–10 reading shifted from 1.027% to 0.243% when the vertical range changed. The scope range matters. Keep input harmonics separate from transformer distortion.

Both generator outputs were independently confirmed off after each run. The final settings were 200 mVpp, 1 kHz, 0 V offset, High Z and 100 mV/div on CH1. The next check needs the owner to confirm the [output hookup](../../../whole-amp/revision-b/mable-output-clips.png). Compare the simultaneous P1 minus B+ voltage at matched drive settings. Do not proceed to full drive with this load.

### Loaded output levels · FB-481 · December 27, 2026

The owner confirmed the illustrated P1 and B+ hookup with both probes at 10×. See [the results](output-levels/index.html) and [measurement contract](output-levels/CONTEXT.md). The output was 4.078 Vpp at the highest 1 kHz step. The second time base gave 4.066 Vpp. Increasing the signal by 5 dB changed the measured gain by −0.02 dB from the reference. The apparent harmonic ratios varied with vertical range. The first capture tool trapped on an interrupt after the 250 mVpp step had shut off. Both independent queries verified both outputs off. The updated signal handler passed an offline cancellation test.

The generator was left in local control at 1 kHz, 200 mVpp, zero offset and High Z with both outputs off. The scope was left on both channels at 1 V/div and 250 µs/div. Keep source and load limits unchanged. Neither a true THD limit nor a maximum drive level follows from this run.

### Five-frequency test · FB-486 · December 27, 2026

See the [compression check](five-tones/index.html). Both probes remained on the output. The [first pass](five-tones/series/summary.csv) reached 1 Vpp drive at 1 kHz, 200 Hz and 82 Hz. The [bass repeat](five-tones/bass/summary.csv) reached the same ceiling at 40 Hz and 20 Hz. No 1 dB drop appeared relative to the generator setting. The source and transformer contributions remain combined. Both generator outputs were independently confirmed off after each run. The generator returned to local control at 1 kHz, 200 mVpp, High Z and zero offset. The scope stayed at 2 V/div on both channels with a 250 µs/div time base.

### Matched input run · FB-491, FB-492 · December 27, 2026

The owner confirmed the [input hookup](../../../whole-amp/revision-b/mable-input-clips.png) with the same load. The [input and output comparison](matched-input/index.html) covers 35/35 matched points. The earlier 40 and 20 Hz repeats provide the output at those frequencies. At 1 kHz and 1.00 Vpp on the generator, the 8 Ω winding received 277.24 mV RMS. The earlier 3.9895 V RMS at P1 to B+ gives 14.39×. No 1 dB drop appeared in the five rising sequences. The last [independent query](matched-input/independent.jsonl) showed both generator outputs off. The Rigol returned to local control. The scope used CH1 at 200 mV/div, 10×, DC and bandwidth limit on. The time base returned to 250 µs/div. CH2 was unplugged.

Use the measured gain to check the available adjustment. Verify the installed system separately. The trials do not establish a maximum clean voltage or the high-level performance of the powered return circuit. Use a covered load, current monitoring and a rated differential measurement for that work.

## Human check
Review for clipping and contact loss. Confirm that every ground stays on terminal 0. Leave SG1 clear. Keep the screen estimates separate from a gain result with a complete measurement error budget.
