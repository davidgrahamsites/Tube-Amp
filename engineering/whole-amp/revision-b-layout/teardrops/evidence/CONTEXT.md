# B1-T evidence

PCB integration owns the receipts for [the selective layout](../index.html).

## Inputs
Use the native [B1-T boards](../../teardrop-review/CONTEXT.md) and the [original fitted boards](../../mated-review/CONTEXT.md).

## Process
Follow [the check commands](../CONTEXT.md). Compare the saved board hashes before interpreting the counts. A hole can have multiple copper tapers.

## Outputs
The three selection files identify the enabled holes. checks.json maps filled layers to their IDs. returns.json compares the five ground sheets. fabrication.json compares drill commands and records the electrical checks. entries.svg shows two filled copper details.

## Human check
Find D602 pin 1 in reverb-selection.json. Follow its ID to checks.json. Compare the front copper with entries.svg and the board in KiCad.
