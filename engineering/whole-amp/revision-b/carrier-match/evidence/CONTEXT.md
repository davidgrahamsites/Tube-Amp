# Carrier match receipt

This folder holds only the generated comparison.

## Inputs
Read the source paths and hash list through [records.py](../records.py). The workspace paths are relative to engineering.

## Process
Run [compare.py](../compare.py) with `--verify` from the parent folder. Use `--save` to replace the receipt after the source data change.

## Outputs
Use [pairing.json](pairing.json) with the [offline report](../index.html). Keep the other circuit records unchanged.

## Human check
Find X2. Confirm the two LC products agree. Compare the largest modeled winding errors for equal and opposed choke resistance.
