# KiCad 10 board adapter

Owner: PCB integration.

## Inputs
Read the B1 schematic exports, placement records, named nets, route records and the electrical review limits.

## Process
Use KiCad 10 to populate the three separate board projects. Keep schematic paths. Gate regeneration on the current board digest. Check the native process exit code. Use cooling_trial.py to verify the four R21 and R22 pours on a temporary Main board. Require both board hashes and the original rules. Store only the insertion patch and the receipt in evidence.

## Outputs
Keep exactly one active board per project, its local rules, and a reproducible comparison record.

## Human check
Open each pair in KiCad. Check the real footprint count, ratlines, outline, connector pin order and rule findings. Compare the status to the saved report.

## Check the two-resistor trial

Use split_cell.py and split_check.py on an isolated copy. Compare the two new branch positions with the Drive sheet. Check every board rule after refill. Leave all saved CAD files unchanged.

## Stage the Power review project

Use review_power.py with --stage once to create the separate Power candidate. Run it without that option to verify the saved candidate. Check both library tables, the 67 native inputs, all three patch identities, 26 sheets and the native clearance board hash. It refuses to replace a project. Keep the full B1 source as a control.

## Stage the Main review project

Use vent_build.py on the paired resistor design. Replay main-vent.patch before refilling the zones. Use the native KiCad interpreter for vent_survey.py. Compare the circles, ground openings, pads and shifted parts with the saved survey. Use review_main.py with the board cache and --stage once. Omit --stage to verify the existing candidate. Check the 19 sheets, 59 design files and inherited rules. Use vent_wide.py only in the cache for the separate 0.50 mm study.

## Rebuild the wider candidate

Use vent_wide.py and wide_survey.py for the larger keepout. Use review_wide.py with the board cache and --stage once. Replay the reversible patch before KiCad fills the board. Compare with the saved native receipt. Run wide_rejected.py with --check for the isolated first attempt. Require three short markers only in that rejected trial. Leave the old layout undisturbed.
