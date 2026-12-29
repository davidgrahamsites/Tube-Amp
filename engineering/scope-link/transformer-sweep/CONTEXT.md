# Loose Mable frequency capture

Owner: Scope Link bench control. FB-476. Keep this dedicated command separate from the direct BNC sweep and app. Allow several minutes per hookup.

## Inputs
Use the verified loose transformer only. Rigol CH1 sine, High Z, 200 mV peak to peak, 0 V offset. Confirm the illustrated setup with the operator before drive. Keep the load fixed. Use 10× at the scope and probes, DC and matched bandwidth. Choose 500 mV/div for both channels for the output or 100 mV/div on CH1 for the input. Keep every ground at 0.

## Process
Use build.sh with an empty temporary directory. With no arguments TransformerSeries prints a schedule without opening the devices. The --output and --input modes each take one new destination directory and enable the generator. Use one mode per confirmed hookup. The session and transport modules own the USB exchange. RangeControl checks the scale. Record saves generator state and three scope images per step. Off is checked on completion and on thrown errors during drive.

## Outputs
Keep screen and generator records with the test. Analyze the simultaneous screen traces offline. Never subtract two separate USB channel sample records.

## Human check
Inspect the 1 kHz references, timebase, trigger, clipping, probe placement and readbacks. Independently confirm both outputs off before any lead move. Compare the same frequencies with the same load. Reject the earlier 8 Ω to B+ trial for output calculations.

## Offline analysis
Run output_report.py on the completed output directory only. Keep the independent off query at independent.jsonl. The fit_output.py module reads the actual outputs and schedule. It accepts only 320 × 234 scope frames with the correct vertical range. Use the 1 kHz component on the paired display as a reference, then evaluate the commanded tone on the other steps. Reject overrange, poor coverage, frequency errors and excessive differential residual. The separate measure_screen.py check tests channel coherence. Common pickup may cause individual checks to fail even when the measured difference is clear. The report identifies duplicate frames by pixel content. It stores the results and a local HTML copy of reader.html with the data and graph embedded. Keep this screen method separate from calibrated measurements.

## Review
Use the repeated 1 kHz levels to check for changes, compare the individual and differential traces, and open any flagged screen. Check both generator states after shutdown. Keep the output and input data at their physical probe locations. Do not infer a transformer response from one winding.

## Matched input · FB-477
Use fit_input.py to read the recorded CH1 screen at 100 mV/div. Verify the footer and grid. Use the center of the yellow stroke and reject narrow transients before fitting the commanded sine. Count identical pixel records only once. Treat variation with stroke selection as an analysis check. It does not establish calibration.

Run gain_report.py on the completed input-sweep directory next to output-sweep. Check both shutdown readbacks, all 99 screens per sweep, the two schedules and the three 1 kHz references. The local gain-template.html displays paired-levels.csv with links to both sets of scope images. Check the flatness of the voltage ratio separately from either winding level.

## Input levels · FB-479
The bench owner checks the single CH1 hookup on the loose sample. Use only the low-level 1 kHz sine with the existing load. See the [test limits](../../component-selection/current-build/1608a-bench-parts.html#one-probe). Keep full drive on hold.

Build with <code>bash build.sh STAGE --levels</code> in this folder. Allow about five minutes for the first run and two minutes for each range check. InputLevels prints schedules offline with no arguments, --preview-range or --preview-top. The live modes --input-levels, --range-check and --repeat-top each take a fresh directory and apply a signal. Start with 100 mV/div, 250 µs/div, 10× and DC on CH1. Only the second and third modes switch to 50 mV/div. Check both outputs off before any lead move. Check the vertical range after an interrupted run.

InputLevels owns the sequence. The generator adapter checks each level with output off, then checks it under drive. Stop on a lost signal, code limit or unexpected scale. The estimate of 13.93 RMS codes per 200 mVpp at 100 mV/div comes from the earlier 1 kHz pilot. It is a tracking check only. The first USB trace can still show the last level. Save it as settle and exclude it. Verify the off state with a fresh read in independent.jsonl. Save the log and the original records.

Run <code>python3 -B level_fit.py FOLDER</code> for the main record. Add --zoom for either 50 mV/div record. The calculation reads each accepted 15,000-byte record separately and writes levels.csv and captures.csv. Use --preview while checking a partial run. Compare the same generator settings across both vertical ranges. The CH1 ratios include the measuring equipment. The next test needs simultaneous P1 and B+ readings. Never use this input test to certify transformer headroom.

Regenerate the local report with <code>python3 -B level_report.py FOLDER</code> after checking the main record and its range and target subfolders. The renderer reads the three group tables. The text in levels.html applies to the FB-479 data only.

## Loaded output levels · FB-481
The Scope Link bench owner uses the illustrated P1 and B+ hookup with both grounds at 0. Keep the load across P1 and B+. Use the low-level 1 kHz check only. Both probes and both scope channels use 10×, DC and the bandwidth limit. Confirm 250 µs/div before starting. Allow about six minutes for both ranges.

Build with <code>bash build.sh STAGE --output-levels</code>. OutputLevels without arguments previews the 500 mV/div plan. Use --preview-wide to see the 1 V/div plan. Live modes --output-levels and --wide each take a fresh directory. They require the correct scale on both channels and use the same High Z 1 kHz sine with zero offset. The early range stops at 250 mVpp. The wider range stops at 358 mVpp. Check shutdown independently after each run. Keep the initial FB-481 partial schedule with the evidence.

OutputLevels owns the sequence. Single-channel raw records check scale and signal presence. Only same-screen columns supply the differential voltage. Run <code>python3 -B fit_levels_output.py OUTPUT INPUT</code> on the FB-481 low and wide captures with the FB-479 input folder. Use --preview to inspect a partial run. Retain the original shutdown readbacks as independent.jsonl. Regenerate the FB-481 report with <code>python3 -B output_levels_report.py OUTPUT</code>.

Review signal levels at 200 mVpp and the top step. Compare the two ranges and time bases. The harmonic ratios from the LCD include digitizing and rendering error. Compare gain only with matched input data. Leave higher drive and maximum headroom open.

## Five-frequency low-power check · FB-486
The owner requested five frequencies with the same temporary load and output probes. This separate test extends the FB-481 ratio check. Keep full drive on hold. Use the loose sample only. Verify both channels at 2 V/div, 10×, DC coupling, bandwidth limit on, 250 µs/div to start. Keep all ground clips at 0.

Build in the Scope Link root with <code>bash transformer-sweep/build.sh STAGE --five</code>. FiveTones prints the first schedule without arguments. The --preview-bass mode prints the repeat schedule. Live modes --five and --bass each take a new directory. The first pass uses series. The repeat uses its sibling bass. Allow about eight minutes for the first pass and four minutes for the repeat. Use the repeat only after reviewing the first pass. Confirm both generator outputs off independently before any probe move.

FiveTones owns the USB sequence. It uses Rigol for drive and RangeControl for the time base. The existing 200 mVpp reading at each frequency sets the starting point. Keep the 1 Vpp ceiling, zero offset and High Z. After verified shutdown at each step, five_fit.py checks the paired screens before another level runs. It has no hardware commands. Stop increasing at a 1 dB drop, a 2 dB rise on the first pass, a high voltage, a failed waveform check or excessive spread. Inspect the reason for any stop. The repeat checks the first pass through 710 mVpp, retains the 200 mVpp comparison, adds the 500 mVpp comparison and checks adjacent levels and the 11.8 Vpp output guard.

Store the original screens, schedule, source readbacks and fits with live.log and independent.jsonl. Run five_summary.py once on each directory. It replays the fits, checks readbacks and writes tables. Run output_five_report.py on the parent to regenerate the FB-486 page after verifying the narrative against the tables. The measured quantity is the output relative to the generator setting. Do not use the result to rate maximum headroom or determine transformer gain without an input measurement.

## Match the input to the five output runs · FB-491 and FB-492

The Scope Link bench owner compares the actual 8 Ω to 0 input with the loaded P1 to B+ records from FB-486. This is a separate test of the loose Mable. The estimated run time is nine minutes. Use the [input hookup](../../whole-amp/revision-b/mable-input-clips.png) only after the bench operator confirms the probe change with both outputs off. Keep the temporary load on the same half winding. Set CH1 to 10×, DC, bandwidth limit on and 200 mV/div. Leave CH2 unplugged. Do not connect either grounded instrument to the high winding return.

Build FiveTones as above. The no-argument preview must match the original 35 rows. The separate --five-input mode takes a fresh capture folder. It applies the same 200 to 1,000 mVpp settings, zero offset, High Z. The last point at each frequency repeats 200 mVpp. Do not increase the ceiling. Save two input displays and two distinct capture requests for the raw CH1 samples at each point. Use five_input.py to check each point only after the generator has shut off. A failed fit, changed scale, stale capture, excessive spread or out-of-range step stops the run. Use a separate readback to confirm shutdown after any run. Preserve that query in independent.jsonl. Restore local control.

Run python3 -B transformer-sweep/pair_five.py INPUT FIVE_TONES from Scope Link to replay the captures, check all three shutdown records and write matched.csv and summary.csv. Use --preview only to inspect a partial record. Run python3 -B transformer-sweep/paired_report.py INPUT on the completed tables. The report uses paired-reader.html and the shared style from five-reader.html. Keep the named sibling folders matched-input and five-tones together. Compare all 35 pairs, both 200 mVpp references and the raw amplitude ratios. Use the fitted gain to check the 1 dB criterion. Keep the 1 kHz amplifier calibration and the installed mute checks separate.
