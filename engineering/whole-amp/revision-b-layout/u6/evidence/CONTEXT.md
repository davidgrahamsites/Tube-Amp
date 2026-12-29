# U6 calculation records

The supply reviewer owns the current generated records. Keep the upstream evidence read-only.

## Inputs

Use the [parent contract](../CONTEXT.md), [trial values](../trials.json) and the hashes in [current.json](current.json).

## Process

Run [assess.py](../assess.py) from the parent folder. Replace only the two named files. Allow a few seconds. Run the verification command in the parent contract.

## Outputs

Read [current.json](current.json) for the assumptions, extrema, failure counts and source hashes. Trace a trial in [rows.csv](rows.csv) by its current increment and original zero-based case index. Read the [report](../index.html) for the decision. Keep one current result set.

## Human check

Compare the saved zero increment with the original U6 power and junction temperatures. Check the +40 mA and +60 mA rows at index 61 against the 16 V floor. Confirm all restricted cooling misses remain visible.
