# Rigol CH1 return check · FB-370

## Inputs
Use the last [five CH2 runs](../2026-12-25-ch2-recheck/CONTEXT.md), passes
11–15. The owner confirmed the cable now runs directly from Rigol DG1022
CH1 to Siglent SDS1062CM CH1. Use 200 mVpp sine, 0 V offset, High Z,
DC and 1×. Leave the Instek and amplifier out of this test.

## Process
Use the same 23 steps and four scope settings on each of five CH1 passes.
Check both outputs before and after each pass. Match the earlier 100 Hz
readings to the same group and its own 1 kHz reference. Compare the means,
spreads and individual readings. Keep the two time periods separate.

## Outputs
Record every new start in attempts.txt. Save the five complete records in
complete.txt. Retain the raw files in Documents/Scope Link Runs.
The bench operator owns the measurements.

## Human check
Check the recorded channel numbers and final output flags. Compare the
scope readings with the plotted points at 50 mV/div and 5 ms/div.

## Result · December 25, 2026

Read the [comparison](index.html), [plot](ports.png), [all ten readings](ports.csv)
and [replay checks](audit.json). At 100 Hz relative to 1 kHz, the five CH1 passes averaged −0.1489 dB. The last five CH2 passes averaged −0.1249 dB. The difference was −0.0240 dB at 50 mV/div and +0.0237 dB at 100 mV/div. Both used 5 ms/div and DC coupling.
Both Rigol outputs showed a dip. The lowest sampled mean was at 110 Hz for both outputs at 50 mV/div. At 100 Hz, CH1 read lower at 50 mV/div. CH2 read lower at 100 mV/div. Returning to 50 mV/div restored the first order. Keep the scope range fixed when comparing the two outputs.
The driver accepted 345 new traces and excluded 95 on timing.
The [screen check](coupling.log) found the DC symbol on all 230 measurement
screens. The [timing check](timing-checks.log) compared both methods on CH2.
The replay verified 690 distinct accepted traces across ten passes.
Keep the 2 partial starts out of the plotted results.
Both Rigol outputs read off after each pass and each partial start.
See the [rebuild instructions](../../sweep/CONTEXT.md).
