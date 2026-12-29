# Carrier results

The carrier reviewer owns these generated records.

## Inputs
Use native exports and [the proof procedures](../proof/CONTEXT.md). Preserve source and output identities.

## Process
Keep only the checked current results here. Record failures and their disposition. Rebuild after any electrical or placement change.

## Outputs
Keep the protected board digests, electrical pin map, native check summaries and the visual review separate from generated KiCad products.

## Human check
Match the input digests to the selected design. Distinguish a successful CAD check from measured performance.

## Electrical response

Read foil-trials.json for direct pad pairs. Use junctions.json with its compressed matrix for the loaded shunt junction. Use [the current path module](../current/CONTEXT.md) for other nets. Treat the unused synchronization pad as a separate intentional open. Exclude it from the 30 named nets.

## Electrical and thermal responses

Use the small rail receipts and 26 signal matrices with both three-terminal outputs. Read board-loads.json for 252 input combinations. Verify four tray calculations at each of four pitches. The [52 retained cases](../heat.html#map) use the 0.25 mm pitch. Compare the separately listed 0.125 mm peaks. Hardware verification remains open.
