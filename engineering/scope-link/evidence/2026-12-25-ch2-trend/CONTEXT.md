# Rigol CH2 drift check · FB-368

## Inputs
Use the original [five runs](../2026-12-25-rigol-ch2/CONTEXT.md). Keep the
Rigol DG1022 CH2 connected directly to the Siglent SDS1062CM CH1.
Use 200 mVpp sine, 0 V offset, High Z, DC coupling and 1×. No amplifier or Instek.

## Process
Repeat the 23 steps five times with the same Scope Link driver. Check the
readbacks, periods and shutdown on each run. Compare each 100 Hz level with
the 1 kHz reference in its group. Plot the actual time from the first run.
Keep the gap between the groups visible. Check the first and last slopes.

## Outputs
Save the five new completed paths in complete.txt. Use attempts.txt for all
new starts. Keep each raw record under Documents/Scope Link Runs. The original
five paths stay in the earlier folder. Owner is the bench operator.

## Human check
Check the 100 Hz screen and 1 kHz screen against the fitted records.
Read both final output flags. Inspect the last three points for continued drift.

## Result · December 25, 2026

Open the [report](index.html), [plot](trend.png), [ten-pass CSV](trend.csv)
and [replay checks](audit.json). Pass 1 measured −0.0489 dB at 100 Hz relative to 1 kHz. Pass 10 measured −0.1221 dB. The slope changed from −0.003139 dB/min on passes 1–5 to −0.001001 dB/min on passes 6–10.
The driver accepted 345 new traces and excluded 95 by period.
All five new passes ended with both outputs off. The ten records contain
690 distinct accepted traces. Time zero is the first pass start.
The measured interval does not identify a faulty part or a thermal cause.
Keep the [measured interpretation](interpretation.txt) with the paired records.
Use the [report instructions](../../sweep/CONTEXT.md) to rebuild.
