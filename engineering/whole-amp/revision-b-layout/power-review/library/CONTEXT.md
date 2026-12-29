# Power review library

Owner: Board integration. This is the review candidate. Keep the B1 inputs intact.

## Inputs
Use the Power and Control project, the J1109 plug changes, the copper changes and the In6 ground windows.

## Process
Keep the schematic, rules, footprint library and filled board together. Use the review_power.py check in the layout native folder. Keep fabrication and power on hold.

## Outputs
Use this revision only for reviewing the new Power design. The active Main and Reverb files stay unchanged.

## Human check
Compare the left-facing J1109 path and the two inner ground cuts with the clearance report. Confirm D3 through D6 use the intended lead spacing.
