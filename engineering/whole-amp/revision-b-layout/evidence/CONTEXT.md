# B1 design checks

Owner: Verification.

## Inputs
Use the staged circuit and current KiCad board files, part and wire tables, voltage classes, and chassis register.

## Process
Reproduce the component and pin comparisons. Run KiCad checks with all findings visible. Keep only the current records here.

## Outputs
Store compact results. Keep simulation, calculated bounds and physical evidence separate.

## Human check
Check report dates, source hashes, missing contacts and insulation findings against the open project.

## Matched fields and fixture cases

Use review-wide records and review-fields.js with the [three-board reader](../review-heat.html). Keep wet-history.json independent. Use load-bank.json and load-bank.js only for the [off-board speaker load](../load-bank.html). The 60 W point is an assumption. Check the source windows against the screen power review.

## Source of each part loss

Read review-device-inputs.json with the [component map](../review-heat.html#inputs). Each electrical case retains 432 entries. Keep 53 unassigned entries blank. Keep the NT630 path in copper. Compare 378 power values, including inactive branches, with the solver's part sum.

## Revised circuit table

Use review-sections.js with review-fields.js. Both bind the same 24 inputs and same 48 fine-grid maps. The remaining 56 solutions cover the 1 mm grid and the mounting alternatives. Compare the selected and baseline circuit power independently of copper loss. Confirm the 12 V regulator section adds 4.100 W at 132 V with the expansion load and quiet audio.

## Two reservoir surfaces

Use the 96 review-cans records for the revised assembly. Compare review-can-loss.json with review-can-sides.json. The first shares lead resistance within each pair. The second varies both lead paths. Keep the leakage rules separate. Open [the reader](../reservoir-heat.html) and compare both case and pad temperatures.
