# Control board trial

Integration owns this part of the [assembly review](../CONTEXT.md).

## Inputs
The electrical panel end list and the last compact panel shaft centers.

## Process
Map shaft-side terminals to circuit names. Keep the expression return separate. Check the trial against the original upper opening.

## Outputs
Keep the trial board separate from Main. Publish trial geometry, data and explicit holds.

## Human check
Compare RV7 and RV602 from the shaft side with RV1. Verify taper, return, link direction and spacing.

## J902
Use j902.py for the P1 side-entry pattern. Start with the KiCad 10 PH footprint. Set its local copy to 1.39 × 1.75 mm for each of three plated pads. Leave the 0.75 mm holes, mating origin and contact order alone. Keep the stock connector model. Use patterns.py for the local library. Check the current board with export.py in KiCad Python and fitting.py in FreeCAD Python. The finished hole range and two lead conflicts remain open. The parent production checks reproduce the earlier pattern in a temporary folder.
