# Switched return windows

The carrier analysis owner compares the four fixed T05-E and T05-F runs. The E and F models own circuit preparation. This folder reads their saved outputs.

## Inputs
Use the signed [E](../revision-e/analysis/CONTEXT.md) and [F](../revision-f/analysis/CONTEXT.md) fixture records. Read the shared [period counter](../revision-e/analysis/cycle_values.py) and [power calculation](../../revision-b/driven/steady_read.py). Use the original 15 V rail settings. Keep the private cache outside the project.

## Process
Run `compare.py MODEL e 1 --short` to check the 18-cycle reference. Use e or f with 1 for 376 kHz and 2 for 424 kHz. Omit --short for the corresponding complete run. Repeat with --check to verify the saved result. The reader does not submit circuit jobs. A missing trace stays open.

## Outputs
Read [the evidence](evidence/CONTEXT.md). Keep individual cycle margins separate from five-cycle current and power readings. This work leaves the KiCad projects and source traces unchanged.

## Human check
Check both sides of the voltage band. Match the winding and bridge settings to the actual circuit. Inspect cycle 14 and the lowest later margin. Compare cycles 711–715 with 716–720 in the same carrier phase. Check the final stored energy term before treating any power difference as a loss. Retain earlier failed runs.
