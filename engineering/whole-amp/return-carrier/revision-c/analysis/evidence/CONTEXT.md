# T05-C calculation results

The carrier analysis owner keeps results separate from the [methods](../CONTEXT.md).

## Inputs
Use the C board stamp, its pin map and the B material assumptions.

## Process
Store one receipt per solution. Resolve shape, resistance and heat with one board identity. Replay each combination.

## Outputs
Keep the source hashes, solved resistance matrices and loss summaries here.

## Human check
Compare the C board hash with the [native seal](../../evidence/seal.json). Inspect each of the four changed locations. Check power balance independently of peak temperature.
