# T05-K component and supply results

## Inputs
See the [board and model list](../CONTEXT.md). Each price source is relative to engineering/whole-amp.

## Process
Use [the parent checker](../check.py) to regenerate the three results after a source revision.

## Outputs
Keep the [U10 selection and open tests](led.json) separate from K.
[Part numbers and prices](parts.csv) and [conditional operating points](summary.json).

## Human check
Verify that the C6 and C9 rows have no extended cost and that no order is approved. Compare the J2 load with the independent maximum at startup.
