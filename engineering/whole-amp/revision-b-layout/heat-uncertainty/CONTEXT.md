# Loss sensitivity on the revised three-board assembly

The heat reviewer owns this comparison. Use the existing current paths and copper temperature correction. Keep the trial sources separate from the amplifier load total.

## Inputs
Use the [electrical comparisons](../loss-tests.html), the [revised assembly](../discharge-heat.html) and the [thermal boundary](../can-performance/CONTEXT.md). Read the exact board and model hashes from each run. The cache argument points to the board calculation folder.

## Process
Run sources_open.py CACHE, then response_open.py CACHE with the cooling mode and grid size. Use target and shielded with 1 and 0.5 mm. Repeat each step with --check. Hold the 220 V Drive current distribution fixed. Apply independent power to one pad pair at a time. Retain separate voltage, charge, ripple and rail assumptions. Check an independent combination against the whole heat solver.

## Outputs
Place compact input records and transfer data in [evidence](evidence/CONTEXT.md). Keep scratch arrays and temporary board data outside the project.

## Human check
Find R244 beside C240. Follow both feed resistors R801 and R802 in the raw supply cases. Check C617 on Reverb. Confirm these are additional loss studies. Keep unknown hardware leakage open.
