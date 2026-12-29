# Rigol CH2 after the wait · FB-369

## Inputs
Use the [first ten passes](../2026-12-25-ch2-trend/CONTEXT.md). The owner
reported waiting more than 30 minutes. Keep Rigol DG1022 CH2 connected directly
to Siglent SDS1062CM CH1. Use a 200 mVpp sine wave, 0 V offset, High Z, DC and
1×. Leave the amplifier and the Instek out of the signal path.

## Process
Repeat the same 23 steps five times. Verify each generator setting, each
waveform period, the saved screens and shutdown. Compare the first group
at 50 mV/div and 5 ms/div against its own 1 kHz reference. Keep the gap
between sets visible. Check for further movement over the last five passes.

## Outputs
Keep new starts in attempts.txt and completed runs in complete.txt.
Retain each original trace under Documents/Scope Link Runs.
The bench operator owns the measurements.

## Human check
Check the plot against the first and last 100 Hz readings.
Inspect the final scope screen and both Rigol output flags.

## Result · December 25, 2026

Read the [comparison](index.html), [plot](recheck.png), [all 15 readings](trend.csv)
and [replay checks](audit.json). Pass 10 measured −0.1221 dB at 100 Hz relative to 1 kHz. The next five averaged −0.1249 dB with a spread of 0.0063 dB.
The driver accepted 345 new traces and excluded 95 by period.
Both outputs read off after each new pass. The replay checked 1,035
distinct accepted traces across 15 passes. No temperature was recorded.
See the [interpretation](interpretation.txt) and the
[rebuild instructions](../../sweep/CONTEXT.md).
