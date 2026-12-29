# Main board with wider copper setbacks

Owner: Board integration.

## Inputs
Use the paired Drive resistors, C141 move, Ø4 mm cutouts and the revised tone and relay paths.

## Process
Keep all native rules, footprints and symbols together. Check the isolated project with native/review_wide.py. Retain only this review candidate and the previous centered design for comparison.

## Outputs
Compare the candidate with the revised Power and Control project and the original Reverb project. Keep fabrication and power on hold.

## Human check
Check the clearance at C14, both ground windows and the space between DR_TREBLE_TOP and COIL_CH. Confirm actual stack alignment and vent capacity separately.
