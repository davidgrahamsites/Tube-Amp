# Top step at 50 mV/div

## Inputs
Use the same loose sample, leads and generator settings as the [main run](../CONTEXT.md). Confirm 50 mV/div and 250 µs/div on the isolated input check.

## Process
InputLevels repeated 100, 200, 350, 358, 350 and 200 mVpp at 1 kHz between two idle checks. The [analysis](../../../../transformer-sweep/CONTEXT.md) uses --zoom.

## Outputs
Check [group results](levels.csv), [record results](captures.csv), [independent shutdown](independent.jsonl) and [scope restoration](restored.png).

## Human check
Compare step 05 with steps 09 and 19 in the main run. Inspect the raw limits and compare the returned levels with rising drive. Keep output headroom open.
