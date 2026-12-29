# Seal observations

## Inputs

Use [the seal factory](../factory/CONTEXT.md) and the two immutable board hashes recorded in [audit.json](audit.json).

## Process

Check the two centered maximum case circles on each board. Distinguish the original terminal lands, masked foil, internal tracks, filled zones and other nets. A via is checked on all layers that it spans.

## Outputs

- [Surface drawing](openings.svg) shows the actual two lands and the empty center slot. The local outer geometry is the same in the two layouts.
- [Inner routing](buried.svg) compares selected inner copper on both boards. It combines the two ground fills in plan view.
- [Audit record](audit.json) gives the original board and source hashes, KiCad polygon counts, nominal land areas, slot geometry, nearby copper coordinates and areas on every layer. All distances are in millimeters. Areas are in square millimeters.

## Human check

Compare the C28.1 pad and the B_SCREEN turn with the nominal maximum circle. Check whether any placement or case tolerance crosses the indicated margins. Review the [report](../index.html) before interpreting buried copper.
