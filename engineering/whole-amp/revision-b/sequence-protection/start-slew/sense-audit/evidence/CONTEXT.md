# Voltage detector results

## Inputs
Use the parent calculator and the CB-338 budget.

## Process
The parent calculator replaces one record. Keep fault checks outside normal tolerances.

## Outputs
Read [bounds.json](bounds.json) for limits and raw corner rows. Only the model is tested.

## Human check
Compare the final upper case with the original CB-338 alert level. Confirm that a shorted lower resistor hides the rising voltage.

The parent transient runner owns [pair.json](pair.json). Compare the four failed controls with the one-path faults. The arithmetic truth table checks two alarm inputs only.
