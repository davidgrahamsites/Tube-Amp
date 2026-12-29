# Copper comparison

The geometry reviewer checks Hertzon import repairs before the field study.

## Inputs
Read the fitted Power and Control board and T05-K board named in replay.py.
Use KiCad 10.0.6 and Hertzon 0.4.28 with KiCad Prism Geometry 0.1.0.

## Process
Run replay.py with the project root and a scratch destination as separate arguments.
Plot two sets of copper layers in a temporary folder. Match the six islands by interior point.
Compare native polygons, plots, repaired rings and reconstructed curves. Hash the boards again.

## Outputs
Review boundary-check.json and boundary-detail.svg against the accepted [evidence](../evidence/CONTEXT.md).
The runner removes temporary plots and replaces only its two named outputs.

## Human check
Find the largest patch of changed copper on each layer. Check the net name, hole count,
plated contacts and gap to the nearest island. Revisit the mapping if a board revision changes.
