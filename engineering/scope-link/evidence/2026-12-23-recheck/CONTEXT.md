# Automatic monitor check · 23 December 2026

## Inputs

Scope Link 1.0 (15), three physical instruments and the [monitor plan](plan.json).

## Process

Capture three CH1 traces, log both supply meters and check generator settings.
The Rigol settings refresh more slowly. Compare all raw codes with the ranges in the log.

## Outputs

[UTC log](readings.jsonl) and three original CH1 CSV files. All three capture points
completed. No setpoint or output switching command was used.

## Human check

Verify that CH1 on the supply is set to 5.000 V and CH2 to 32.000 V.
Each meter read 0.000 V and 0.000 A. These are USB readbacks only.
