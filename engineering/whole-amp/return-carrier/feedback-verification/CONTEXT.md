# T05-H verification · FB-464

The board reviewer owns the checks across the native layout, circuit studies, and published review. Keep the [board](../feedback-layout/CONTEXT.md) and [loop calculations](../feedback-recheck/CONTEXT.md) separate.

## Inputs

Read the sealed H and G files, trial circuit, three part assignments, pinned LoopViz reader and six circuit records. The [layout](../feedback-layout/index.html) owns geometry. The electrical reviewer owns the local stability sweep. The supply, distortion and noise reviewers own their B1 controls.

## Process

1. Run the H replay described in the layout contract. Leave G and H in place. Use temporary copies for fresh exports.
2. Run route_check.py with the thermal313 Python and pinned LoopViz source. Add --check for a numerical replay. Check four paths at two resolutions and two 80 °C copper conditions.
3. Check the selected packages against mainland records. Repeat the circuit comparisons with each model's stated limits. Compare the native pin graph with the electrical model.
4. Inspect the local board reader and the review at desktop width. Keep the human review separate from the computer checks.

## Outputs

Read the [review](index.html) and [receipts](evidence/CONTEXT.md). Finish when all design checks have results and deviations have a disposition. No permission to purchase, fabricate or operate follows.

## Human check

Trace EQMID from pin 7. Verify pin 6 sees R219 and the branch through R220. Inspect the C148 termination at the existing ground via. Check the assembly process, temperature and startup before any hardware decision.

## Repeat the check

Use python3 -B views.py --check to compare the layout diagram with the two native geometry exports. Use python3 -B verify.py --check to compare the project, active part assignments, rerun records and check counts. Run the individual module commands when an input changes. The summary verification reads completed results. It does not launch KiCad or solve new operating cases.
