# First pass at five frequencies

## Inputs
The [bench owner](../CONTEXT.md) confirmed both probes on the loaded output. Inspect [CH1](verify1.png) and [CH2](verify2.png). The [schedule](schedule.csv) contains every planned step.

## Process
Check the source at each step. Fit the two simultaneous traces after shutdown. Use 200 mVpp as the opening reference and repeat it before changing frequency. Two image files can contain identical waveform pixels. Count these once.

## Outputs
The [log](live.log) records 31 completed groups. The [summary](summary.csv) shows the highest drive reached at each frequency. The [screen table](frames.csv) retains duplicates with flags. The [independent query](independent.jsonl) verifies shutdown.

## Human check
At 82 Hz the 2 dB rise occurred at the ceiling. Inspect 40-4 and 20-4 for the earlier rise that paused the climb. Compare with the [bass repeat](../bass/CONTEXT.md). A positive change cannot establish core saturation.
