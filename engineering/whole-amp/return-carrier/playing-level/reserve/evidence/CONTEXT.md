# Loaded return margin data

## Inputs
The circuit reviewer uses the [matched input models](../CONTEXT.md) for each trial.

## Process
Check bank totals, held trim, pulse shape, transformer equations and final levels. Reject any early stop.

## Outputs
Keep the numerical comparisons and source identities separate from the scripts.

## Human check
Verify the negative margin control and the narrowest passing case. Treat all results as simulations.

## Record map
Use summary.json for the comparison and hold.svg for the duration plot. Travel records the listed parts and physical pad dimensions. Tone records have 30 runs per option. The avg files use cycle 18. Tags heavier and lighter identify the two carrier endpoints. The last number is the maximum step in ns for switching. The soak files contain one averaged fundamental for every cycle from 14 to 720. Use the grade files to separate the older gain resistor class. The [winding cases](../winding/evidence/CONTEXT.md) use a separate turns ratio.
