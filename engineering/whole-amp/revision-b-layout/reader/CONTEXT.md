# B1 board and thermal readers

Owner: Local inspection tools for the electric build.

## Inputs
Read the board surveys, copper maps, parts table, thermal runs and audit records from ../evidence.

## Process
Match each board hash. Preserve the top-view coordinate frame. Show case identity and missing inputs with every heat view. Keep calculations outside the reader.

## Outputs
Write reader data under ../evidence. Serve the viewers directly from the local HTML files. Never start hardware or submit a board.

## Human check
Follow D201 and R803 on Power and Control. Compare their pads to the KiCad file. Change to Reverb. Check the tank return path and the fault labels.

## Compare the same grid cells

Read the saved Main face grids with drive_fields.py. Keep the original and the trial at the same 220 V Drive point. Use drive_compare.js and drive_compare.css on [the comparison page](../drive-heat.html). Run drive_fields.py --check to compare the generated data. Tap the original R22 hot pad and compare its location on both views. Verify that the temperature below each map follows the selected face.

## Inspect the heater pair

Use heater_data.py for the reviewed numbers. The calculation in heater_calc.js supplies heater_view.js. Check the [hot wire pair](../heater-heat.html#pair) with heater_test.cjs. Compare 0.60 m each way at 80 °C for the two tinned wire sizes. The 1.5 mm² pair should exceed the complete 20 mΩ limit even with zero contact resistance.

## Compare Power board heat maps

Run plug_fields.py after the heat comparison. Run it again with --check. Open [the maps](../plug-heat.html#maps). Compare both faces from the front. Confirm D5 moves while J1109 stays fixed. Run plug_test.cjs with the browser environment from the other reader checks.

## Compare the revised set

Run review_fields.py and repeat with --check. Use review.js and review.css in [the local reader](../review-heat.html). No external connection is needed. Run node review_test.cjs with the local screenshot cache. Check all 432 selections, every load, board and face combination and the layer directions. Compare target and restricted with a common color scale per board. Verify the hottest face value on each map against its source file.

## Select the Drive lead path

Use lead_choices.py and repeat with --check. Use lead.js and lead.css in [the local viewer](../lead-heat.html). Run node lead_test.cjs with the local screenshot cache. Compare R145 part and pad temperature at both ends of the range. Check 135 choices on each grid in both cooling modes at each reader width.

## Bind part heat and external power

Use speaker_windows.py to match the circuit, line, feedback, drive, steps and last two 100 ms windows. Use review_fields.py and review_table.py in that order. Repeat both with --check. Use review_test.cjs to verify both face selections, the case with the largest part loss, the open entries and the 26 W warning. Read 1.1 to 1.2 s for quiet and 0.8 to 0.9 s for the other cases.

## Match the 50 circuit sections

Use review_sections.py to match all part references to a board, a named circuit section and a heat profile. Run review_fields.py, review_sections.py and review_table.py. Repeat with --check. Run review_test.cjs and sections_test.cjs with the screenshot folder. Follow the 132 V comparison to U4. Check 220 V Drive against quiet. Confirm both split pairs appear once on Main sheet 06. Use the highest pad temperature for each cooling case independently.

## Reservoir surfaces

Build the 96 sets of coefficients with reservoir_inputs.py. Repeat with --check. Use can_branches.js for the two surface equations and reservoir.js for the controls. Run can_branches_test.cjs to compare all 77,760 pairs. Run reservoir_test.cjs with a temporary screenshot path to exercise both widths offline. Open [the reservoir reader](../reservoir-heat.html) and choose C30 at half. Compare the pad and surface.
