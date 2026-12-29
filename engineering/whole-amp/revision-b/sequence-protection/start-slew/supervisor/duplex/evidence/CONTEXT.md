# Duplex calculation receipt

## Inputs

Use the parent supervisor receipt and the two models in [this module](../CONTEXT.md).

## Process

The [checker](../check.py) owns this file. Compare the saved results with a fresh calculation before review.

## Outputs

[duplex.json](duplex.json) stores extreme cases, ramp times, power estimates and paired logic failures.

## Human check

Find the missed shared controls. Compare the full-fault and healthy voltages of both 5 V choices with the original range.

## Replacement study

The [separate checker](../reset_check.py) uses the original TI model, CB-503 resistor profiles and the revised independent inputs to produce [reset.json](reset.json). Check both 1 µs rail-drop controls. The 4.75 V cold start and rearm tests must remain distinct from sudden loss.
