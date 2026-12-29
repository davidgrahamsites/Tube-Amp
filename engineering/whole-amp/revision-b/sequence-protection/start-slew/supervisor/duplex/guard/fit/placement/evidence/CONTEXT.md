# Lower cabinet calculations

Owner: T06 mechanical reviewer.

## Inputs
Use ../inside.py and ../trial.py to calculate geometry from the inputs in the parent contract. ../draw.py reads the resulting part boxes.

## Process
Run both checks in ../ with the instructions there. Update the current receipts only after reviewing the changed trial.

## Outputs
check.json holds dimensions in millimeters, checks and input hashes. model.svg shows two projections. The first requires fixed assemblies as context. The second omits the upper equipment.

## Human check
Confirm that the AC resistor case stands upright and the supply lies flat. Verify that both 10-inch cases pass the changed-body tests while the 12-inch case fails. Keep the upper tray conflict visible.
