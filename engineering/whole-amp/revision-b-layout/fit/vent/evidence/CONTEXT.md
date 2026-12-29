# Vent calculation record

Owner: mechanical integration. This folder holds the read-only results for the B1 vent check.

## Inputs

Use [the fit check](../check.py) with the sources in [the module contract](../CONTEXT.md).

## Process

Run the command in the parent contract. Add `--write` to replace the result after confirming the source revisions. Do not edit calculated values.

## Outputs

[checks.json](checks.json) records source hashes, dimensions, projected copper, aperture trials and margins. The [plan](axes.svg) shows both projections. Distances are in millimeters. No changes to the board files.

## Human check

Compare the pad references above each can with Main in KiCad. Confirm the exact part, vent position and gas path before accepting the assembly.

## Separate centered trial

The [centered check](../centered.py) records the cut, copper, body and marking limits in [centered.json](centered.json). The [two local views](centered.svg) show the nominal openings. Match the Main hash before comparing the two circles with the native board. Confirm the actual vent location separately.

[The sensitivity table](sensitivity.json) compares four sets of offsets from [the translation check](../sensitivity.py). It keeps the original traces fixed. Compare the moved pads with the routed board separately.

[The routed geometry](wide.json) and [ground projection](paths.svg) use the separate board with a 3.65 mm ground exclusion radius. Match the board hash to the [native check](../../../evidence/main-wide-check.json). Inspect both altered signal paths and the adjacent relay trace.
