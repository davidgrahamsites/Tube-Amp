# Supply supervisor evidence

## Inputs

The [supervisor checker](../check.py) owns this folder. Use the original CB-338, CB-340 and CB-357 records and the local circuit assumptions.

## Process

Run the [documented check](../CONTEXT.md) from the parent folder. Only the explicit save command replaces the receipt. Keep no extra copies or simulation waveforms.

## Outputs

[supervisor.json](supervisor.json) stores source hashes, divider limits, timing witnesses, power estimates, 5 V receiver comparisons, latch results and two ngspice time steps. This is calculated and simulated evidence.

## Human check

Compare the two raw crossings with the prior 20.703746 V limit and the lower 18.508106 V step. Check the 15 RC paths per step size. Keep current decay and physical timing separate.
