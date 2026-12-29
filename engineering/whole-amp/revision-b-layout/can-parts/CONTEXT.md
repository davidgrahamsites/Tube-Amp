# Reservoir capacitor check

Owner: Power board component review. The PCB integration owner maintains the board, heat models and project records.

## Inputs
Read the [China sourcing decision](../../../../brain/records/DEC-023-china-sourcing.md), [maker and seller records](sources.json), [B1 parts](../evidence/b1-positions.csv), [spread positions](../spread/evidence/power-geometry.json), [formed-lead trial](../capture/patterns.py), [electrical records](../evidence/loss-drive-242-64.json) and [target heat inputs](../evidence/cans-spread-target-0.5-453-drive-64.json).

## Process
Keep the source observations in sources.json. Run `python3 -B check.py` in this folder to rebuild the arithmetic. Run `python3 -B check.py --check` to check the saved evidence. Review changes to maker conditions and source hashes before updating the authored report. No CAD, solver, sourcing transaction or physical work runs here.

## Outputs
Open [C29 and C30](index.html). Use [evidence.json](evidence.json) for source hashes, substitutions and clearances. The [check](check.py) reads the saved drive window. It leaves all shared files untouched.

## Human check
Match the exact 22 × 35 mm part to the 600 V row. Verify the 10 mm pitch and both polarities. Keep the 5-minute leakage limit separate from continuous hot leakage. Check the C28 form and vent space against actual assembly dimensions before accepting fit. Keep the China order open until the seller, price, payment and Shanghai delivery are confirmed.
