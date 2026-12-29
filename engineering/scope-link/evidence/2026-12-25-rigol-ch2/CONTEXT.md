# Test B · Rigol CH2 to Siglent CH1

## Inputs
Use FB-362 and the FB-361 23-step diagnostic with Scope Link 1.1 (20)
drivers. The owner moved the BNC to the Rigol CH2 output. Keep the Siglent
on CH1. Exclude the Instek and amplifier. Owner is the bench operator.

## Process
Check both outputs before each run. Apply a sine at 200 mVpp, 0 V and High Z
to Rigol CH2 only. Reuse the same four range groups. Capture three traces
per setting and check the trace periods, settings and shutdown. Compare
each range with its own 1 kHz reference. Allow about 15 minutes for five runs.

## Outputs
Preserve each dated run under Documents / Scope Link Runs. Index five
complete sets. Keep partial records separate. Require all 345 accepted
traces and both output flags off at the end.

## Human check
Confirm the BNC ends. Compare 100 Hz and 1 kHz screens with the raw fits.
Check the Rigol output lights after the series.

## Completed · 25 December 2026

Open the [report](index.html), [plot](comparison.png), [comparison](comparison.csv)
and [replay audit](audit.json). See [all attempts](attempts.txt) and the
[five measured runs](complete.txt). Both early attempts are excluded.
One lacked a settled waveform. The next saved no readings before restart.
The [restart check](recheck.json) found both Rigol outputs off.

All 115 steps passed. Accepted 345 traces and excluded 95 by period.
Both Rigol outputs read off after every pass. The mean was −0.0673 dB
at 100 Hz relative to 1 kHz. The first and last readings were −0.0489 dB
and −0.0854 dB. Compare the ports again after the level settles.
The record cannot assign a cause to the generator, cable or scope.
Rebuild only this report using the [sweep instructions](../../sweep/CONTEXT.md).
