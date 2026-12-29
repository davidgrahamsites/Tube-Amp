# Direct BNC audio sweep

## Inputs

FB-351 and FB-353 through FB-360. Connect Rigol DG1022 CH1 directly to
Siglent SDS1062CM CH1 by BNC. Use DC, 1× and 50 mV/div. Set the English
MEASURE rows 2, 3 and 5 to CH1 Vmax, Vmin and Freq. Both Rigol outputs must
be off. Leave the Instek out of the signal path.

## Process

[Scope Link](../app/CONTEXT.md) owns the menu, chart and repeat count.
SequenceDriver.swift owns 31 CH1 sine settings and shutdown. Range.swift
verifies each timebase change. Record the waveform and screen together.
If a pair fails the frequency or waveform check, save it under a rejected
name. Try twice more at most. Never count the rejected pair as a reading.
Verify every generator parameter. A frequency-only error during the sweep
allows one FREQ retry after checking CH2 and the other settings. Display.swift returns local control. The session
and transport folders own the shared drivers. Record.swift preserves the USB
data. ScreenMeter.swift reads fixed LCD glyphs. SweepMetrics.swift checks the
frequency and calculates Vpp and whole-cycle AC RMS. SweepArchive.swift
publishes a summary only after all steps and shutdown checks pass.

For a separate command-line run, build with bash sweep/build.sh EMPTY_FOLDER.
Release the two USB ports in the app. Use AudioSweep --run RUN_FOLDER/readings
and save stdout to RUN_FOLDER/readings.log. Use AudioSweep --summarize RUN_FOLDER
on the new recording. The menu performs these steps directly. A USB loss can
prevent shutdown. Check the physical output if OFF cannot be confirmed.

## Outputs

Each run owns a new folder inside Documents/Scope Link Runs. The app lists
completed sweep.csv records. Keep interrupted run data with its log. Retain
original screen files, raw codes, settings and captures.csv. The earlier
[reference](../evidence/2026-12-23-sweep/CONTEXT.md) has an independent
transcription in lcd.txt. analyze.py rebuilds the historical CSVs from that
transcription. plot.py draws a single result. audit.py verifies a run without
writing to it. A record with 31 measured points and a later shutdown
failure requires independent OFF evidence. Keep the failed log. The report
marks the failed automatic shutdown separately. compare.py reads one prior CSV and four new CSVs. It writes
comparison.png and comparison.csv to a separate folder. Run report.py with
the prior folder, four complete folders in time order and a destination. It
checks all five records, writes audit.json and links the evidence in index.html.
The command reads the original capture files in place. Keep the dated folders.

## 100 Hz diagnostic

For FB-361 use bash sweep/build.sh EMPTY_DIRECTORY --dip. This builds the
standalone DipCheck tool with the app drivers. Use --check NEW_FOLDER to
read the initial state. Only use --measure NEW_FOLDER for the direct CH1
BNC test. That option switches on Rigol CH1. Save stdout in readings.log
beside the new readings folder. Leave the Instek out. Verify both outputs
OFF afterward. Do not disconnect under signal.

Use python3 -B sweep/dip_analysis.py RUN_DIRECTORY FIT_CSV for the four
groups in this test. Compare only like ranges. dip_report.py renders the
dated [FB-361 page](../evidence/2026-12-23-dip/index.html) from that record.
The 19 rejected trace count and example coefficients belong to this run.

### Test B · Rigol CH2 to Siglent CH1

Use [FB-362](../evidence/2026-12-25-rigol-ch2/CONTEXT.md) for the five repeats.
Confirm the cable before starting. Keep the Siglent on CH1. Release both
USB devices in Scope Link. Build the same DipCheck tool. Use
`--check-ch2 NEW_FOLDER` to read the entry state with both outputs off.
Only `--measure-ch2 RUN_DIRECTORY/readings` enables Rigol CH2 for this test.
Use a new directory for each run. Redirect stdout to readings.log in it.
Keep the logs if a check fails. Verify both outputs off after every run.

Use `python3 -B sweep/dip_analysis.py --source 2 RUN_DIRECTORY RUN_DIRECTORY/fits.csv`.
Keep each completed path in complete.txt in run order. Keep all attempts
in attempts.txt. dip_compare.py takes the prior CH1 fits.csv, the five
CH2 fits.csv files and one output directory. It compares like groups
and writes comparison.csv and comparison.png without instrument access.

Run `python3 -B sweep/dip_series.py evidence/2026-12-23-dip evidence/2026-12-25-rigol-ch2`
to rebuild the FB-362 report after the five runs. dip_audit.py verifies
the step order, raw periods, fits, screen files and output states.
It checks the first group by a second RMS calculation. dip_series.py
owns the dated interpretation and renders the links, table and plot.
Do not use this dated interpretation for a later test.

### Ten-pass drift check · FB-368

Use [the second set](../evidence/2026-12-25-ch2-trend/CONTEXT.md) for
passes 6 through 10. Keep its two manifests separate from FB-362. Repeat the
same CH2 procedure. Use dip_trend.py for the offline replay. It checks both
manifests, the first set against its original audit, and each accepted trace.
It calculates the three time slopes and the paired levels at 100 Hz and 1 kHz.
dip_trend_plot.py draws the chart from the ten ordered rows. Use the same
first scope setting throughout the comparison. Read the last three levels
before deciding if the drift slowed.

To publish the dated report, read the rows from dip_trend.analyze and
record the interpretation in the second folder under interpretation.txt.
Run `python3 -B sweep/dip_trend_report.py evidence/2026-12-25-rigol-ch2 evidence/2026-12-25-ch2-trend`.
The report owns index.html, trend.png, trend.csv and audit.json in the second
folder. Keep each historical record unchanged. Check the rendered math and
confirm the dashed interval spans the actual gap between the two sets.

### After the wait · FB-369

Use [the third set](../evidence/2026-12-25-ch2-recheck/CONTEXT.md) for passes 11 through 15.
Use the same CH2 procedure. Keep the three manifests separate.
dip_trend.py owns the timing, replay and slopes for complete sets of five.
dip_tables.py formats the shared HTML rows. dip_recheck_plot.py plots the
full series and the final five levels. dip_recheck_report.py publishes the
offline report. From the Scope Link folder, use
`python3 -B sweep/dip_recheck_report.py evidence/2026-12-25-rigol-ch2 evidence/2026-12-25-ch2-trend evidence/2026-12-25-ch2-recheck --data-only`.
Check trend.csv, audit.json and recheck.png. Compare the change across the
pause with the spread of the five new levels. Save the reviewed conclusion
in interpretation.txt in the third folder. Repeat the command without
`--data-only` to publish index.html. Check both time scales on the plot.

### Compare the two Rigol outputs · FB-370

Use [the return set](../evidence/2026-12-25-ch1-return/CONTEXT.md) for five new CH1 passes.
Use DipCheck --check and --measure on the confirmed direct CH1 cable.
The frequency sequence, settling time and four scope settings match FB-369.
DipCheck averages one tenth of an expected period for edge timing only.
It records this choice in readings.log and saves every original sample.
Reject a mean period error of 1.5% or more. Reject individual spacing errors
at the larger of 2.5% or six samples. Preserve failed starts separately.

dip_audit.py checks the period method used at acquisition. dip_trend.py
accepts either explicit source in analyze_run. dip_ports.py replays all ten
runs with the same timing check, also checks unaveraged timing and compares
CH1 passes 1–5 with CH2 passes 11–15 only. dip_noise.py measures residuals
and repeats the fit with large isolated deviations omitted as a separate
sensitivity check. Use all original accepted samples for the main plot.
dip_ports_plot.py aligns by pass order within each set. Check the difference
sign and match both output labels to the readbacks.

Use `python3 -B sweep/dip_ports_report.py evidence/2026-12-25-ch2-recheck evidence/2026-12-25-ch1-return --data-only`.
Check ports.csv, audit.json and ports.png in the second folder. Compare each
tone at matching scope settings. Subtract the change at 1 kHz from the
change at 100 Hz. Retain coupling.log from the CH1 DC symbol check on the
23 measurement screens per run. Use the mask in ScreenMeter.swift at
columns 3–25 and rows 217–223. Save the reviewed conclusion in
interpretation.txt. Run the command again without `--data-only` to write
index.html. This step reads only saved data.

### Compare Siglent inputs · FB-371

Use [the new set](../evidence/2026-12-25-siglent-ch2/CONTEXT.md) for the two
groups of five. The [reference](../evidence/2026-12-25-ch1-return/complete.txt)
lists the last five complete passes on Siglent CH1 with Rigol CH1 fixed.
Keep the direct BNC on Rigol CH1. Connect the other end to Siglent CH2.
Keep both outputs off while changing the connection. Use CH2 DC, 1×,
50 mV/div, 25 ms/div, CH2 trigger and CH2 MEASURE rows.

Build as for FB-361. Use `DipCheck --check-input2 NEW_FOLDER`.
Verify the cyan CH2 label and both Rigol output flags.
Use `DipCheck --measure-input2 NEW_RUN/readings` only for this connection.
This enables Rigol CH1. The older `--measure-ch2` drives Rigol CH2.
The new input choice controls trace requests, range changes and readbacks.
ScreenMeter checks the cyan CH2 label, DC symbol and range at each step.
Measure all groups at 200 mVpp, High Z and zero offset. Save readings.log.
Keep the 1 kHz reference within its setting. Verify both output flags.
Use `/opt/homebrew/bin/python3 -B sweep/dip_analysis.py --source 1 NEW_RUN NEW_RUN/fits.csv`.
Record every path in attempts.txt and only verified paths in complete.txt.

dip_inputs.py verifies the 15 complete runs and checks the baseline against
the earlier audit. dip_inputs_plot.py draws each set by pass within that set.
Run the saved screen checks in [checks](../checks/CONTEXT.md). Use
`/opt/homebrew/bin/python3 -B sweep/dip_inputs_report.py evidence/2026-12-25-ch1-return evidence/2026-12-25-siglent-ch2 --data-only`.
Use the native ARM Python interpreter to match the original fit arithmetic.
Check inputs.csv, inputs.png and audit.json in the last folder. Save the
conclusion in interpretation.txt. Repeat the command without `--data-only`
to publish index.html. Check each legend label against the saved channel.
For FB-374, preserve resume-reference.json, resume.log, resume.json and
resume.png. The audit compares all six earlier CH2 pass digests and values
with that reference. It checks the separate shutdown readbacks, calculates
the pass 6 to 7 gap and marks the interruption. The finished comparison
requires all ten CH2 passes. Use the partial mode only on a paused set.

### Compare both Rigol outputs on Siglent CH2 · FB-380

Use [the confirmed BNC path](../evidence/2026-12-25-ch2-to-ch2/CONTEXT.md).
The source is Rigol CH2. The scope input is Siglent CH2. Leave Rigol CH1 off.
Use the same four measurement groups and timing limits as FB-371.
DipRoute.swift owns the four channel pairs. Only the measurement options can
enable a signal. Use `DipCheck --check-both2 NEW_FOLDER` before the test.
Verify that both outputs read off. Use `DipCheck --measure-both2 RUN/readings`
for each pass. Keep readings.log with the original files. Verify the scope
waveform even when the output settings match. If a waveform clips, stop,
check both output flags and exclude the attempt. Keep that evidence.
Run `/opt/homebrew/bin/python3 -B sweep/dip_analysis.py --source 2 RUN RUN/fits.csv`.
Log every attempt. List only complete passes in complete.txt.

Use [DipScreens](../checks/CONTEXT.md) for the recorded LCD frames.
dip_pair.py checks all 20 complete passes against the retained recordings.
dip_pair_plot.py draws four sets with each 1 kHz reference kept in its group.
Use `/opt/homebrew/bin/python3 -B sweep/dip_pair_report.py evidence/2026-12-25-siglent-ch2 evidence/2026-12-25-ch2-to-ch2 --data-only`
to rebuild pair.csv, audit.json and pair.png. Review the results and record
the interpretation in interpretation.txt. Repeat without `--data-only`
to write the report. Confirm the first set on each Rigol output has five
passes. Check the sign of the difference between the two outputs.

## Human check

Compare the screen voltages at 100 Hz and 1 kHz with their CSV rows.
Check the 16 kHz and 20 kHz generator readbacks and the two output flags in
readings/after.json. Verify the last screen no longer shows the tone.
