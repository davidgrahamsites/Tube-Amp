# Thermal conduction through T05

The carrier thermal reviewer owns this model. This folder reads the exact carrier material and the selected electrical load. It does not change a native project.

## Inputs
Use the [native board](../board/CONTEXT.md), [current responses](../current/CONTEXT.md), [component loss model](../heat-inputs/CONTEXT.md) and the [full-board heat solver](../../revision-b-layout/heat/CONTEXT.md). Keep a single numerical thread. Save large arrays in the model cache.

## Process
Run material.py with the model cache path, with and without --thin. Repeat with --check. Retain the actual plane openings. Apply the same laminate and copper conduction model as the amplifier boards. Hold via wall thickness at 15 µm. Keep component power separate from track and barrel loss.

## Outputs
Save model identities, geometry summaries and case results in [evidence](../evidence/CONTEXT.md). Keep the carrier separate from the amplifier enclosure.

## Human check
Locate the electrical opening around each via in the inner supply plane. Check that heating from external windings never enters the carrier. Compare heat to both faces against the total applied watts.

## Heat paths

Run heat_load.py with the cache path, then repeat with --check. Run trials.py with the cache followed by foil:pitch:air for nominal and thin foil, 1, 0.5, 0.25 and 0.125 mm grids, and open and restricted air. Solve the 1 mm cases first. Repeat with --check. Check the [heat balance](../heat.html#balance). The reference uses all 59 positions, including the four mounting holes with zero power.
