# Copper trial records

## Inputs

Use the [factory](../factory/CONTEXT.md) and frozen [J1109 patch](../../mating/evidence/j1109.patch). Use the exact board identity in [checks.json](checks.json).

## Process

Apply [spread.patch](spread.patch) after the J1109 patch and before zone refill in the private project. Verify the refilled board against the native record. Verify the [transfer manifest](thermal-inputs.json) before using the loss maps.

## Outputs

- [power-geometry.json](power-geometry.json) preserves the 212 plug-trial positions. [spacing.json](spacing.json) contains the new gaps, overlap projections and adjacent plane areas. [faces.svg](faces.svg) and [tracks.svg](tracks.svg) show the selected copper.
- [voltage.json](voltage.json) bounds warm RMS stress at the retained B_RECT overlap. [legs.json](legs.json) compares two copper grids. [branch-changes.json](branch-changes.json) lists eight groups relative to B1. Five groups changed from the plug trial.
- [power-foil.json](power-foil.json) and [power-plane.json](power-plane.json) supply the single-path and full ground losses. Use the plane file for the full ground tiles.
- [power-ports.json](power-ports.json) indexes the signed [terminal bases](power-ports.npz). [power-enable.json](power-enable.json) and its [basis](power-enable.npz) retain the unchanged control geometry. The manifest records exact matches to prior geometry.

## Human check

Open the [report](../index.html) and compare both midpoint tracks with the physical pad pairs. Check the layer change, the retained B_RECT overlap and the thermal result before any board decision. These records contain no bench result or physical approval.
