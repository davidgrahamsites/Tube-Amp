# Mechanical comparison evidence

The layout reviewer stores one current result here.

## Inputs

Use the physical board features and verified source records from [the reader](../basis.py).

## Process

Generate the machine record and drawing from [the calculator](../measure.py). Compare both against the native board files and the independent assertions.

## Outputs

Use [room.json](room.json) for measurements, calculation inputs and source hashes. Use [plan.svg](plan.svg) to inspect the local geometry.

## Human check

Verify that the orange volumes stay separate from wiring. Compare projected obstacles at the correct height. Geometric area does not determine thermal conductance.
