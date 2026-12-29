# Unpowered inspections

Owner: Assembly evidence. T17.

## Inputs
Read the three B package lists, conductor and harness ledgers and one-unit study.

## Process
Compare the contacts. Preserve unused pins and the separate return junction. Keep physical evidence blank.

## Outputs
Prepare inspection records in the adjacent evidence folder. Do not create or change any board.

## Human check
Check JR6 and RV602 against the installed parts and the keyed view. Stop on an unverified match.

Run register.py --check and verify.py in this folder with Python 3. Use register.py --write to refresh the blank file after an approved drawing change. Preserve filled records outside the template. Read records.py for the input joins. Use cards.py for the derived inspection groups and checklist.py for checks on the complete unit. Verify the 783 drawing links, 32 open pin assignments and two links at NT630. Inspect off-drawing branches separately. No automatic release.

Use 2,181 blank checks. Keep four `Termination` records for the two capacitor ends on C29 and C30. Keep all eight resistor bodies in the voltage review even though two bottom parts terminate at common. Confirm the [fault limits](../bleed.html#limits).
