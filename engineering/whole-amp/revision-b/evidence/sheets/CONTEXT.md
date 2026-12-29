# Schematic inspection sheets

Owner: Electrical verification. Preserve the inspected drawing at reading size.

## Inputs
Use the native KiCad schematic and recorded sheet list for each study. Use the CLI output. Keep text and vector geometry intact.

## Process
Run the [inspection check](../../drawings/inspect_sheets.py) against an external SVG export. Remove the volatile export date from the SVG title. Check each full sheet and magnified region before revising an inspection record.

## Outputs
Keep one copy of each approved visual reference here. Use the corresponding audit file for magnified views and checksums.

## Human check
Open a full-size sheet. Trace a named input through the connected parts. Zoom in on each marked region and check the pin name, junction, wire and text spacing.
