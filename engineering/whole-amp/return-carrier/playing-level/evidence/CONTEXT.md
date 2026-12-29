# Loaded return evidence

## Inputs

Use the [parent module](../CONTEXT.md), the two verified T05-F circuit texts and the
sealed T05-K circuit. Keep the local semiconductor and waveform cache read-only.

## Process

Use the parent commands in order. Change `--check` to `--save` only for intentional
recalculation. Rebuild summary.json after affected receipts. Keep one current record
per test. Do not copy the model libraries or raw waveforms here.

## Outputs

| Record | Calculation owner |
|---|---|
| original.json | original.py rebuilds the loaded PA340 comparison |
| tone.json | compare.py checks the 783 pF example |
| direct.json | direct.py verifies individual frequencies and the drawing start |
| adjust.json and limit.json | adjust.py repeats with 781 and 780 pF |
| strong.json | strong.py applies both source levels and checks time resolution |
| refit.json and margin.json | refit.py and margin.py check two lower capacitor sums |
| switch-heavier-783-10.json and switch-heavier-781-10.json | switching.py records two incomplete pulse simulations |
| differential.json | differential.py checks a Fourier estimate against earlier pulses |
| summary.json | verify.py checks the inputs, limits, case count and pulse arithmetic |
| response.svg | plot.py draws the response from the stored samples |

## Human check

Locate the 783 pF case in summary.json. Subtract the 124.669965 V lower limit from
the averaged result, then from the pulse estimate. Read the solver stop before
interpreting either margin.


## Isolated receiver

The [split records](split/CONTEXT.md) hold the separate 780 pF attempts.
Read them alongside the two full-circuit attempts. Check all four stop times.
