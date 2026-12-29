# Commissioning evidence

Owner: T18. Offline records for the complete amplifier.

## Inputs
Read the approved test plan, safety and isolation review, measured resistive load and four calibrated, coherent single-channel records. Identify the same operating point in all four. Review verification conditions in ../acceptance.html.

## Process
Use compare.py to validate separate files through the FB-344 analyzer. Use watts.py for the resistance and voltage bounds. Run verify.py --check with Python and NumPy to exercise software only. Run schedule.py --check for the stage matrix and its source links. The --write option saves synthetic checks and a blank form. Keep real files separate.

## Outputs
Use the JSON results on standard output and the blank record in ../evidence. Keep any actual run in its own evidence location. No automatic sign-off or instrument control.

## Human check
Check that a false third harmonic at 3 kHz appears at only one rate in the alias control. Reject an uncalibrated export and a mismatched load. Any release decision needs separate approval.

## Maintain the revised future checks

Use [the commissioning plan](../acceptance.html#order) with `schedule.py`. Keep separate records for the return levels, two shutdown memories, actual JP027 pins and the hot resistive load. Rebuild an empty template only. Confirm all 75 IDs and blank measurement fields with `--check`. A solver result cannot fill a commissioning row.

Use [the auxiliary record requirements](../aux.html#next) in the existing 75-row template. Verify the J4 branch, controller, isolated bias startup, U7 input and both sinks separately. Keep the unloaded filter separate from the connected carrier. Include error bounds in all current comparisons.

## Read speaker power separately

Use [C61 and C72](../speaker-test.html#record) with speaker_record.py. Keep both simultaneous channels in the same calibrated CSV. Keep the speaker voltage and current sensor voltage in their stated order. Use reactive.py for power, delay and uncertainty. Run `test_speaker.py --check` with the same Python and NumPy setup as verify.py. Check 20.803110 W by hand. Confirm reversed polarity, lost timing and the 45 kHz control. The schedule accepts only its exact blank file or the known previous blank file. Preserve every edited sheet.

Use [both socket records](../socket.html#probe) with C14 and each of the seven idle rows. Record cathode returns separately. Keep bounded meter loading and source motion distinct. Preserve occupied sheets.

## Keep the socket and winding records separate

Use [both grid returns](../idle.html). Run `test_pins.py --check` and `pins.py ../evidence/idle-synthetic.json` from this folder. Check both nonnegative current paths and opposing current. Verify 15,552 bounds and 48 invalid inputs. Use [the two winding halves](../winding.html). Run `test_winding.py --check` with NumPy. It checks the 275 mA setting against the later calibration, eight sample ticks on each side, initial thermal state ranges and clipping. Read only saved converter records with `winding_record.py`. Keep the 546 mA example unresolved. The 550 mA sine crosses the slow comparison in the synthetic test. No instrument control or physical sign-off.

## Bind continuous and individual records

Use [the continuous event record](../winding.html#sequence) for C20 through C50 at five-row intervals. Read `winding_events.py samples.csv metadata.json events.json`. Compare `test_events.py --check` with `test_winding.py --check`. Require 748 interval comparisons and intact thermal state. For each quiet record run `pin_budget.py idle.json common.json` and see [the mounted meter](../grid-limits.html#meter). Check `test_budget.py --check` and `test_pins.py --check`. Preserve the individual and total intervals. No event time or allocation sets a hardware limit. Run `schedule.py --check` to confirm 75 blank rows.

## Read the source history

Use [the saved history format](../bias-source.html) with `bias_source.py source.csv metadata.json`. Confirm `test_source.py --check` reports 7,203 groups and 34 input rejections. Compare shared sample limits with the simple pair limits. Record only actual data with known errors and timing. No release decision follows.

## Separate the request from contact travel

Use [the synchronized timing record](../contact.html#clock). Run `action_timing.py source.csv metadata.json timing-trace markers.json` with a separate, intact high-speed record. Review the time base, channel skew, agreement with the source, measured request and both contact edges. Accept null for an unknown marker. Check that `test_timing.py --check` covers 1,296 interval pairs and 25 invalid records. Keep all 75 actual commissioning records blank.

## Check the length of every recovery

Use [the recovery reader](../winding.html#coverage) on a saved recording with its paired metadata and markers. Supply the minimum usable sample count from the test plan. Check `recorded_every_recovery` and `record_decision` separately. The first field can be false even if a crossing was observed. Run `python3 -B commission/test_recovery.py --check` in the revision B folder. Confirm that 32 of 9,600 samples leaves 9,568 missing in both synthetic examples. Preserve all blank records.
