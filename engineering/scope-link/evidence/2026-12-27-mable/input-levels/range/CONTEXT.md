# Vertical range check

## Inputs
Use the same loose sample and leads as the [main run](../CONTEXT.md). Use 50 mV/div and 250 µs/div with 10× CH1.

## Process
Use InputLevels in range check mode. Measure five driven settings between two idle groups. Use the offline analysis with --zoom.

## Outputs
Check [measurements](levels.csv), [individual records](captures.csv), [shutdown](independent.jsonl) and [scope restoration](restored.png).

## Human check
Compare the 350 mVpp step with the 100 mV/div run. Look for clipped peaks and pickup.
