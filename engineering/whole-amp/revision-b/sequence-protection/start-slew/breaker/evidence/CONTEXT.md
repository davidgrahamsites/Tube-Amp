# Series cutoff evidence

The T06 power reviewer owns these generated receipts.

## Inputs

Use the [fault fixtures and run commands](../CONTEXT.md). Capture the actual model settings, time steps and limits.

## Process

Keep the two interleaved matrix files and the three initial case files together. The parent checker restores case order. Retain rejected physical conditions as controls. Reject any electrical run that starts more than 1 mV from its requested reservoir voltage.

## Outputs

Read [summary.json](summary.json) for hashes and calculated limits. Use [qualify.json](qualify.json) for the complete feed, [return.json](return.json) for discharge faults and [lock.json](lock.json) for early loss of drive. The installed files are four cold-start simulations. No hardware was operated.

## Human check

Read row 8 of qualify.json. Subtract the fault time of 100 µs from the last feed crossing. Confirm the 10 µs allowance is already included. Check that row 62 exceeds 150 µs.
