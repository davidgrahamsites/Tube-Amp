# T05 ripple results

The return ripple reviewer owns the receiver samples and ripple calculation.

## Inputs
Use the [study contract](../CONTEXT.md) and [T05 endpoints](../../evidence/choke-screen.json).

## Process
Keep the [AC export](../sample.py) separate from the [offline calculation](../review.py). Verify the source hashes, harmonic count, units and load direction.

## Outputs
Retain [load.json](load.json) and [ripple.json](ripple.json). Replacing the first requires a fresh calculation of the second.

## Human check
Confirm 15 sampled frequencies and the two independent direct checks. Compare one pair loss with the two RMS currents. Keep the first failed fit out of the selected data.
