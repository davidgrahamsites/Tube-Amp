# B1 current and copper loss

Owner: Electrical analysis

## Inputs
Read the saved KiCad boards, the matching native hash records and comparison.json. Use the pinned LoopViz checkout.

## Process
Check each DC path independently. Integrate link losses and compare the sum with I²R. Separate foil and plated hole losses.

## Outputs
Write the current and loss results to ../evidence. Keep plotting independent of the solver.

## Human check
Trace each selected pin in KiCad. Check the current and the foil thickness. Do not use loss density as a thermometer.

## Check the cathode branch

Use split_path.py for the branch fed from J1003 pin 6. Check the GND window and mesh. Keep the return assumption separate from the simultaneous board losses.
