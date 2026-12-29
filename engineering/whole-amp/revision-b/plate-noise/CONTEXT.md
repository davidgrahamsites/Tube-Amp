# Clean input resistor noise

The signal reviewer owns this FB-460 calculation.

## Inputs
Read the seven signed J1 fixtures and the last settled idle voltages. Use the existing local ngspice libraries and model cache.

## Process
Run `python3 -B plate-noise/noise.py` from revision-b. Add --check to compare with the saved result. Inject one small AC source at a time. Keep DC conditions fixed.

## Outputs
See the [evidence](evidence/CONTEXT.md) and [six checks](../../../circuit-workflow/six-checks.html#noise).

## Human check
Check the R4 voltage and the output node. Distinguish resistor noise from complete amplifier noise. Check the actual part noise index before accepting a change.
