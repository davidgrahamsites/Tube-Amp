# Wiring allocation

Integration owns this part of the [assembly review](../CONTEXT.md).

## Inputs
The 154 original paths, populated contact file, panel assignments and chassis earth contract.

## Process
Reconcile circuit ends first. Count a wire as retired only for a proposed board connection. Repeat the error tests and compare retained leads with added links.

## Outputs
Write the connection and harness comparisons in ../evidence.

## Human check
Follow a control connection from its original header to its intended board location. Check the two independent mute signals.

## Check a changed board
Use the existing connector and harness schedules. Run envelopes.py, poses.py, mating.py, travel.py, withdrawal.py, loose.py and sections.py in that order. Run mating.py, withdrawal.py and sections.py with FreeCAD Python and its lib directory on PYTHONPATH. Run the other scripts with Python 3. Use -B. Use --save after an intended change. Recheck clearance.py. Rebuild the reader after the board packet and input hashes agree. Inspect the seven early stops and the withdrawal of J1109. Do not reduce a plug model until a drawing or physical measurement supports the change.
