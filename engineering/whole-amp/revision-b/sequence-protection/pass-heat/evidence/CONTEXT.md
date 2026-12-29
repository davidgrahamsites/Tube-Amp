# Preamp heat receipts

The power review owner maintains these generated files.

## Inputs

Use the paired 132 V records under [program](../../program/CONTEXT.md) and the linked manufacturer data.

## Process

Use the [parent procedure](../CONTEXT.md) to rebuild and compare the receipt. Keep all hardware flags false.

## Outputs

Read the powers, record times, energies and visual comparison limits in [stress.json](stress.json).

## Human check

Check the signed change in first-device energy between the two ramps. Keep the first violation on the abrupt control. Check the printed case temperatures before using any graph.
