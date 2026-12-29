# Guard test evidence

## Inputs
Use the [supply trial](../CONTEXT.md) and the original cases.
## Process
The supply reviewer regenerates and checks the stored measurements with the local Python modules.
## Outputs
Keep compact JSON run summaries and failed controls. Leave simulator files in temporary storage.
## Human check
Compare both signs of feed current. Read failures separately from the total completed.

## Review order

Start with [summary.json](summary.json). The source sequences and circuit hashes are checked by [verify.py](../verify.py). Interleave each numbered family by taking row zero from all files, then row one and so on. Full and combined contain repeated stress cases. Keep the 145 matched cases separate from the 235 combined set. Preserve the failed controls even when an alternate circuit clears the same event.
