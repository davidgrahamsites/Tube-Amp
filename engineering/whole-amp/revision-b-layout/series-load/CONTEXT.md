# U6 load with the T05-F control

The supply owner checks the extra J2 current on the installed Power feed. Preserve the earlier [U6 projection](../u6/index.html) and the [control circuit study](../../revision-b/return-safing/index.html).

## Inputs
Read the original bridge current allocation, both return control current tables, the 464 auxiliary cases, the installed feed resistances and the previous verified supply decks.

## Process
Run [feed_limits.py](feed_limits.py) to find each load. Subtract the allocated current once. Round the extra current up for the direct circuit study. Keep the old U4 input and the installed U4 input separate. Report failed input limits even when regulation remains possible.

## Outputs
Use [evidence](evidence/CONTEXT.md) for current, raw supply and heat results. Keep the large circuit cache outside this folder.

## Human check
Follow row 61 through the positive reservoir, U4 branch and U6 branch. Compare the raw floor with the installed U4 and U6 limits. Verify J2 voltage, D1 drop, control timing and load on hardware before any release.
