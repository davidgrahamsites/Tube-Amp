# Gain resistor evidence

## Inputs
[Candidate data](../candidates.csv) and the three Main board paths in [the review](../CONTEXT.md).

## Process
Run the [checker](../check.py) with `--check` from the parent folder. Keep the saved result separate from the editable register.

## Outputs
[Static stress and fit results](results.json). No instrument readings are recorded here.

## Human check
Compare R911's 85 °C power limit with the [manufacturer's curve](../index.html#parts). Confirm that both transfer and mounting remain open.
