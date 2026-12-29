# Tray clearance receipt

Owner: T06 mechanical reviewer.

## Inputs
Use the controlled sources and alternatives in ../check.py, ../volume.py, ../controls.py and ../space.py.

## Process
Recompute from the parent with python3 -B check.py. Compare the complete output. Preserve the negative controls.

## Outputs
fit.json stores dimensions, source hashes and named comparison cases in millimeters. It does not contain a hardware result.

## Human check
Verify the existing negative wall and Power board results for both Cajun depths. The fresh air, cable, hardware and thermal limits still need independent checks.
