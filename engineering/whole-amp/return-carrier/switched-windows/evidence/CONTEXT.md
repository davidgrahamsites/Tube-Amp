# Switched return records

## Inputs
Use the [comparison reader](../compare.py), signed short checks and the time-limited records named in [the contract](../CONTEXT.md).

## Process
Check the board, circuit and waveform identities. Reference all levels to FX_RETURN. Use the same 20 kHz input and compare only the named cycle windows.

## Outputs
Keep one compact result for each completed board and carrier case. Include current, loss and margin data. Store the full traces in the private cache.

## Human check
Compare the minimum margin with its cycle number and the lower and upper limits. Check that a missing end window never passes. Never extend E or F results to G or H.
