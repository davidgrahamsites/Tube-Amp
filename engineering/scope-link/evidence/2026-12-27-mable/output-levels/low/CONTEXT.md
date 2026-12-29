# Initial P1 and B+ reading at 500 mV/div

## Inputs
See the [output record](../CONTEXT.md). The operator confirmed both 10× probes. Check the [CH1 setup](ch1.png) before adding [CH2](idle.png). Confirm 250 µs/div.

## Process
The original schedule lists 21 planned groups. Only 01 through 06 ran on this scale. The 250 mVpp setting showed that higher levels could exceed the screen. Stop before the next drive step. The first capture tool trapped in its interrupt handler after the verified shutdown of group 06. A separate read confirmed both outputs off. The offline interruption check covers the revised handler. This folder keeps the original schedule and log.

## Outputs
See the [last 250 mVpp display](06-3.png), [log](levels.log), [independent query](independent.jsonl) and [comparison](../results.csv). Files marked ch1 or ch2 and ending in .bin are separate raw reads. The first reply can be stale.

## Human check
Use only complete groups. Inspect the top of the yellow trace. Check the voltage at the three settings repeated on the 1 V/div range. Never subtract the separate raw records.
