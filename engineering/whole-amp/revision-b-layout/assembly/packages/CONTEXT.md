# Parametric package outputs

Integration owns this part of the [assembly review](../CONTEXT.md).

## Inputs
Part dimensions and local lead frames from ../geometry.

## Process
Rebuild solids with the FreeCAD factory. Check every STEP file after importing it again.

## Outputs
One current STEP body per distinct mechanical recipe. Use the receipt to find repeated instances.

## Human check
Check the underside of the body and confirm the lead direction, mounting height and polarity.
