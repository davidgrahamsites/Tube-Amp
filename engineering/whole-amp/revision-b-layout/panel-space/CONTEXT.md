# Main connector and lid clearance

Own the projections of the Main connectors and the control panel.

## Inputs
Use the [three review boards](../mated.html), board-fit dimensions, wire map and the measured opening in the mechanical fit register. Read inputs.py for the native board and frame checks.

## Process
Run envelopes.py, panel.py and review.py in this order with the LoopViz environment. Repeat each with --check. Run panel_test.cjs with Node and the external screenshot folder. Keep Chrome headless.

## Outputs
Read the [trial viewer](../panel.html). Keep the script, dimensions and [calculation records](evidence/CONTEXT.md) separate.

## Human check
Set the 12 mm front turn. Find the 0.989 mm interference. Turn the wires to the rear. Move the opening. Confirm that extra joint depth changes the lid requirement.
