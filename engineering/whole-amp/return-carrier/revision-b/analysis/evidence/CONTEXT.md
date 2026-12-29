# T05-B electrical and thermal data

The analysis owner maintains generated outputs in this folder.

## Inputs
Use [the analysis module](../CONTEXT.md) and the protected [candidate](../../board/CONTEXT.md).

## Process
Write only from reviewed calculators. Repeat the calculation with --check and compare the reference hash, geometry and energy balances.

## Outputs
Save the small JSON receipts and signal arrays here. Keep large plane and temperature arrays outside the project.

## Human check
Find the board hash in the native receipt. Compare it to every electrical record. Verify the hardware flag is false.
