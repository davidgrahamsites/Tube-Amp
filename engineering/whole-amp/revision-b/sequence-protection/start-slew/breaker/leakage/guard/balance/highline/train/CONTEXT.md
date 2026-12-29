# T06 extended pulse train

Integration owns this additional test of ripple phase.

## Inputs
Use the local pass-stage ports in [the startup fixture](../simulate.py). Preserve the winding, excitation, sampling delay and limits.

## Process
Advance the four pulse clocks by exactly 20 ms. Score every open and return interval. Run each voltage in a separate process. Check one mains cycle or more. Keep the last four samples of the regular trial as a separate comparison.

## Outputs
Keep the aggregate for each setting under evidence. Report incomplete or missing intervals separately.

## Human check
Check the clock phase and both switch states at the smallest threshold margin. Do not extend the coverage to the full RUN interval.
