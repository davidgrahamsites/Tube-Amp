# Initial charge step

The startup model owner checks an extra 680 Ω section ahead of the existing 680 Ω and 180 Ω paths.

## Inputs
Use [the drawing sensitivity](../CONTEXT.md) and the existing bypass model. Change only the initial series section and its switch.

## Process
Use entry_trial.py to repeat one 14 s solve per case. Read native turn-on stresses with step_duty.py. Check the timed switch separately from guard logic and blocked starts.

## Outputs
Store the turn-on records in evidence. Keep the human report with the choke trial.

## Human check
Trace both existing contacts and the added section separately. Require independent review of the extra switch, its insulation and its power source. No hardware or board change follows.
