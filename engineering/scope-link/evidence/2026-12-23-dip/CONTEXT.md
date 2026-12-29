# 100 Hz dip investigation

## Inputs
FB-361. Use the five complete CH1 records and Scope Link 1.1 (20) drivers.
Keep the direct BNC cable as connected. Exclude the Instek and amplifier.
Owner is the bench operator. Allow about three minutes of acquisition.

## Process
Compare the existing 100 Hz and 1 kHz trace levels. Keep Rigol CH1 at
200 mVpp sine, zero offset and High Z. Vary only the Siglent range or
timebase within each repeated test sequence. Return both outputs to OFF.
Preserve the settings, captures, logs and a clear account of any failures.

## Outputs
Save a diagnostic report and the per-trace readings. Keep source files in
the sweep module. Report a limitation when one cable and one channel pair
do not distinguish causes.

## Human check
Check the actual cable ends and confirm unchanged wiring for the first test.
Compare the 100 Hz to 1 kHz ratio at each range. Confirm both output flags
and verify the final screen has no tone.
