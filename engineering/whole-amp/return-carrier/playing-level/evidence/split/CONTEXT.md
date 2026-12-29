# Isolated bridge receiver

## Inputs

Use [the K split adapter](../../switching.py), the 780 pF
[average results](../margin.json) and [the probe](../../split_probe.py).

## Process

The probe keeps the same pulse sources and receiving circuit. Remove only the
upstream command generator from the receiver solve. Keep both ideal supplies.
Run each case in its own process. Repeat using the parent commands.

## Outputs

The heavier.json and lighter.json records preserve the stop time or completed
output, solver status, applied pulse count and source hashes.

## Human check

Check the stop time against 900 µs. A row that stopped early gives no switched
voltage. Never use the averaged voltage in place of a missing switched result.

