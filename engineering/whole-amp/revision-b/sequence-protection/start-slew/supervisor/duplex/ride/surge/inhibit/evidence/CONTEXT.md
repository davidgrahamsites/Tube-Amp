# AC inhibit evidence

## Inputs and process
The [calculator](../replay.py) checks the earlier split loads without changing them. Use the [parent replay](../CONTEXT.md).

## Outputs
[limits.json](limits.json) holds modeled phase counts, single and paired faults, current limits and hardware requirements.

## Human check
Review the 220 V T1 result first. The 250 ms window alone loses a hidden delayed restart.
