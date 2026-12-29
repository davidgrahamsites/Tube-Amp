# Electric review set

The PCB integration owner combines one Power and Control project, one Main project and one Reverb project. Keep the return test carrier separate.

## Inputs
Use the [early feed factory](../early-feed/CONTEXT.md), [paired rule checks](../pair-rules/CONTEXT.md), [wide Main](../wide-review/CONTEXT.md) and [electric Reverb](../cad/reverb/CONTEXT.md). Use the checked KiCad 10.0.6 installation.

## Process
Create the Seat trial from the signed discharge design. Run the checks in the early feed contract. Run validate.py with the KiCad CLI path and the staged early-feed folder. The script accepts a candidate only if it passes the pin comparison. It creates the review folder once. Replay with the KiCad CLI path followed by --check. Review the evidence before making a separate revision. This process never updates a saved board in place.

## Outputs
Read the [three projects](../boards-review/CONTEXT.md) and [native receipts](evidence/CONTEXT.md). Each project keeps its own net rules and schematic. Shared footprints have one definition.

## Human check
Compare the project tree with the three open design files. Read the [218-pair review](../channel-space/index.html). Check H4 against the tray. Keep the winding, spacing, cooling, assembly and physical test decisions open.
