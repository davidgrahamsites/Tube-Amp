# Compare the two Siglent inputs · FB-371

## Inputs
Use Rigol DG1022 CH1 only. Compare two new sets of five direct BNC passes
on Siglent SDS1062CM CH2 with the [five CH1 passes](../2026-12-25-ch1-return/complete.txt).
Use the same 200 mVpp sine, zero offset, High Z, DC coupling and 1× scale.

## Process
Use the 23-step [diagnostic](../../sweep/CONTEXT.md). Check both output flags
before and after each pass. Check the actual input and vertical scale.
Keep the Instek and amplifier outside the test. Separate interrupted starts.

## Outputs
Keep the start list in attempts.txt and the verified sequence in complete.txt.
Retain each acquisition in Documents/Scope Link Runs. The bench operator owns
the records. Keep each set of five visible in the comparison.

## Human check
Match the saved CH2 trace and DC symbol to the screen. Check the 100 Hz
and 1 kHz levels in each set. Verify both outputs read off at shutdown.

## Result · FB-374 · December 25, 2026

Read the [report](index.html), [plot](inputs.png), [15 readings](inputs.csv)
and [audit](audit.json). Rigol CH1 stayed fixed. At 100 Hz relative to 1 kHz, the mean was −0.1489 dB for the last five Siglent CH1 passes. Siglent CH2 averaged −0.0761 dB on passes 1–5 and −0.0818 dB on passes 6–10. All three sets used DC coupling, 50 mV/div and 5 ms/div for this comparison.
The dip near 100 Hz appeared on both Siglent inputs. It was shallower on CH2 in all four measurement blocks. The CH2 dip deepened by 0.0057 dB from the first set to the second. Most of that change occurred between passes 6 and 7. Passes 7–10 averaged −0.0829 dB and spanned 0.0008 dB. The time between input tests and the interruption prevent us from assigning the dip to one instrument or the cable.
The ten complete CH2 passes include 690 accepted traces. They rejected
190 individual captures on timing. The [screen checks](screens.log)
verified 230 CH2 measurement screens and 20 entry and shutdown screens.
The full replay checked 1,035 distinct traces across both inputs.

## Interruptions and recovery

A settings mismatch stopped the first setup before pass 3. The separate
read showed 1 Hz and both outputs off. Pass 3 then succeeded.
USB communication failed after step 17 in the first attempt at pass 7.
The driver could not confirm shutdown at 13:44:57 UTC. A separate OFF
command confirmed both outputs off at 13:45:59 UTC. An independent read
confirmed both off at 13:46:29 UTC. See the separate recheck records under
the excluded folders in [the audit](audit.json). Keep the interrupted traces.

The owner reported a black Rigol screen with no fan or lights and later
reported that the equipment was working again. The cause remains unknown.
A [new check](resume.log) confirmed both Rigol outputs off. The [Rigol
readback](resume.json) showed 5 Vpp on CH1. The driver set and verified
0.200 Vpp before enabling it. The [Siglent screen](resume.png) confirmed CH2.
The [pass 1–6 checksums](resume-reference.json) matched the replay.
The complete pass 7 began 18.32 minutes after pass 6 shut down.
Treat the two parts of the second set separately when examining drift.

Both outputs read off after every completed pass. The driver sent the
local control command. The Siglent returned to 25 ms/div and 50 mV/div
on CH2. Use the [rebuild instructions](../../sweep/CONTEXT.md).
