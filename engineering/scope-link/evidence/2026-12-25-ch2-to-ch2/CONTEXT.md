# Rigol CH2 to Siglent CH2 · FB-380

## Inputs

The owner confirmed a direct BNC connection on December 25, 2026.
Use the [100 Hz procedure](../../sweep/CONTEXT.md) and [previous Rigol CH1 results](../2026-12-25-siglent-ch2/index.html).

## Process

Run two sets of five passes on CH2. Keep Rigol CH1 off. Use a 200 mVpp sine,
zero offset and High Z. Check Siglent CH2 DC, 1× and 50 mV/div on entry.
Check shutdown after every pass. Preserve incomplete attempts separately.

## Outputs

Store run paths in attempts.txt. Add only complete passes to complete.txt.
Keep the raw traces and screen records in their original run folders.

## Human check

Compare the 100 Hz and 1 kHz screens. Confirm CH2 on each instrument,
the 50 mV/div range in the first group and both output flags off at shutdown.

## Acquisition notes

The owner confirmed the BNC connection. The Scope Link driver owns the
23 steps, readback and shutdown. Allow about 30 minutes for ten passes.
The [entry check](entry.log) found both outputs off. Rigol CH2 was set to
a 5 Vpp ramp. The driver set a 200 mVpp sine and read the settings back
before enabling CH2. The first 1 kHz record reached both digitizer limits.
The driver stopped and verified both outputs off. The [first attempt](attempts.txt)
contains the original trace and settings. No valid step came from that start.
The next attempt began with both outputs off and the CH2 sine setting in place.
The scope then showed an unclipped waveform. The cause of the first result is unknown.

The first attempt at pass 5 completed the 1 kHz step. The Rigol reported
80 Hz, 200 mVpp and output on at the next step. The Siglent then recorded
only counts 125 through 134. The driver stopped and verified both outputs
off. The entire pass ran again with a clean 80 Hz screen. The first five
complete passes averaged −0.0678 dB at 100 Hz relative to 1 kHz. The cause
of the signal loss is unknown. See the saved steps in [all starts](attempts.txt).

## Completed · FB-380 · December 25, 2026

Read the [comparison](index.html), [plot](pair.png), [CSV](pair.csv) and
[verification record](audit.json). With Siglent CH2 fixed, Rigol CH2 averaged −0.0678 dB and −0.0652 dB in two sets of five. The ten-pass means were −0.0665 dB on Rigol CH2 and −0.0789 dB on Rigol CH1. Compare 100 Hz with 1 kHz at 50 mV/div and 5 ms/div.

The dip remained on all four connections. On Siglent CH2, the new five-pass means were −0.0678 dB and −0.0652 dB at 100 Hz. The second dip was 0.0025 dB shallower. Across ten passes per output, the difference between the Rigol outputs fell from 0.0124 dB at 50 mV/div to 0.0025 dB at 100 mV/div. It returned to 0.0126 dB at 50 mV/div. Keep the scope range fixed when comparing outputs.

All 230 steps passed. The driver saved 690 accepted traces and rejected
190 individual captures on timing. Incomplete starts excluded from the
means totaled 2. The [screen check](screens.log) covered 230 readings and
20 entry and shutdown screens. The audit checked 1,380 distinct traces on
Siglent CH2, including the earlier Rigol CH1 passes. See the [manifest](complete.txt)
for new data and [all starts](attempts.txt) for failed and successful attempts.

Both outputs read off after every complete pass. The driver returned the
scope to 25 ms/div and 50 mV/div on CH2. It sent the local control command
to the generator. The project record covers the direct BNC connection only.
Use the [rebuild procedure](../../sweep/CONTEXT.md) for offline analysis.
