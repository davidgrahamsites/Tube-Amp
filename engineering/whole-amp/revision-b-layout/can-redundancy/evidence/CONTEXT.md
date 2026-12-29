# Read the discharge study evidence

The fault reviewer owns this folder. Keep only the generated records and drawing.

## Inputs

Use the [rebuild instructions](../CONTEXT.md) and the verified temporary Power project. No component or board files belong here.

## Process

Keep the three route comparisons separate. Check the source hash, refilled SHA-256 value, changed conductors, connection tests, ground paths and native rule results together.

## Outputs

- [Fixed 90° route](native.json), [DRC](drc.json) and [initial faults](opens.json) cover the first 0.40 mm branch.
- [91.8° placement](rotated-native.json), [DRC](rotated-drc.json) and [faults](rotated-opens.json) keep the long 0.40 mm branch.
- [Selected 0.32 mm neck](wide-032.json) and [0.40 mm control](wide-040.json) cover the two 1.00 mm tails. Each record contains its own DRC result and faults.
- [Decision](decision.json) and [scaled plan](bank.svg) summarize the current comparison.

## Human check

Match the selected board hash before using a solver result. Check that each isolated charging terminal still has a discharge path. A broken capacitor terminal leaves an unverified charge.
