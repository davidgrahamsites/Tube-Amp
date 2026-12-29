# C29 and C30 mechanical space

The layout reviewer owns this read-only fit calculation. It compares the current Power and Control board with the wider Main board in the tray. The integration owner controls all board files, cables and release decisions.

## Inputs

Read the two native boards, their receipts, the trial tray, the Rubycon and diode dimensions, the larger Main clearances and the reservoir heat comparison. The [reader](basis.py) checks board identity and reads every component courtyard. All coordinates are millimeters.

## Process

Use the existing thermal313 interpreter with sexpdata and Shapely. Run `python3 -B measure.py` here. Run `python3 -B test_room.py` for the geometry and thermal cross-check. Keep each process on one thread.

## Outputs

Read [the room check](index.html), [scaled drawing](evidence/plan.svg) and [numbers](evidence/room.json). Keep procedural inputs separate from generated evidence. The cable reservation is a proposal for the cold assembly check only.

## Human check

Check the actual sleeve diameters and nearby diodes. Check the fitted height of C28. Compare both cut centers with the two vent locations. Verify that no plug, harness, clip or cover crosses either reserved volume. Leave power, purchase and release on hold.
