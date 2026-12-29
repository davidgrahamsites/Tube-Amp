# Distortion comparison records

## Inputs

Use the [module procedure](../CONTEXT.md) and the signed warm deck for 198 V. The two channel curves use the same fixed supplies and resistor load.

## Process

[Assemble](../assemble.py) two windows at both step sizes per input. Keep every result, including a missed stability check. [Verify](../verify.py) the tone, power, total distortion, crossings and interpolation controls.

## Outputs

Read [all windows and signatures](results.json), [individual harmonic voltages and phases](harmonics.csv) and [the average output cycle from each final window](cycles.csv). Retain only the current exports. The unprocessed solver arrays and private models stay outside the project.

## Human check

Read the Clean 11.026 mV row in both tables. Confirm the second through tenth harmonic magnitudes reproduce the listed total. Compare the low-level minimum with the older crossing study before changing the circuit.
