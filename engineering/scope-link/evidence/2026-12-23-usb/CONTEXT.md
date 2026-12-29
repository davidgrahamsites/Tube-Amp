# Three instrument check · 23 December 2026

## Inputs

Installed Scope Link 0.9. Physical SDS1062CM, DG1022 and GPD-3303S.

## Process

Read all three units in order for three rounds. Pause 500 ms after each round.
Compare the standard output byte for byte with the saved log.

## Outputs

[UTC log](readings.jsonl) and three CH1 CSV files. All nine device reads passed.
Every trace contained 15,000 raw codes. No output or setting command was sent.

## Human check

Verify that trace 2 spans codes 123–133. Check the two 32 V settings against
both 0.000 V meter readings. The 32 V settings are not measured voltages.
