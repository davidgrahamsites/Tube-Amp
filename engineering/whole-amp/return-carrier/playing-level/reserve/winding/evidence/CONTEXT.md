# T05-K winding results

## Inputs

The [winding reviewer](../CONTEXT.md) owns the stored comparisons. Each case uses the paired voltage and current sources, the B1 gain stage and the loaded K circuit. The separate loose-test comparison uses the staged instrument readings.

## Process

Run the [listed commands](../CONTEXT.md#process) from the parent folder. Keep one current result per case. The quick check verifies saved numbers and input identities. A full replay runs the solver again.

## Outputs

- [AC cases and conditional search](ac.json) include the retained trim controls and five cycle estimates per endpoint.
- [Heavier switched](heavier-switched.json) and [lighter switched](lighter-switched.json) contain five cycle readings each.
- [Heavier averaged](heavier-average.json) and [lighter averaged](lighter-average.json) contain the cycle 18 comparison and circuit levels.
- [Summary](summary.json) records the loose winding comparison, circuit identities, trim calculations and direct comparisons.

## Human check

Check both 20 kHz limits on every switched cycle. Compare cycle 18 with its averaged result and its earlier AC estimate. Confirm that no measured reading was assigned to the installed amplifier.
