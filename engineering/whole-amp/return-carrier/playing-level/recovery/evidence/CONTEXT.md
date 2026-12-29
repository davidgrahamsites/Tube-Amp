# T05 recovery results

## Inputs
Use the original [direct and isolated tests](../../CONTEXT.md) and [the recovery procedure](../CONTEXT.md). Integration owns this evidence.

## Process
Compare fingerprints first. Count each original case once. A second step size checks accuracy. A full 780 pF case checks the boundary between the command circuit and receiver. Neither adds to the original four. Reference 2 uses the lower winding. Reference 3 uses the upper winding.

## Outputs
- summary.json records the next trial totals, case count, residuals and source hashes. The effective values include the model of the board. Keep the actual trim open.
- diagnose.json preserves the two stopping examples and the C150 diagnostic. The missing capacitor applies only to the diagnostic control.
- ac.json compares four loaded conditions at DC and 161 frequencies each. The two references use the same terminal equations.
- 783 and 781 use the complete 376 kHz model. 780H and 780L use the original isolated receiver at 376 and 424 kHz. fullH and fullL keep the command stage connected at 780 pF.
- A filename ending in -low.json uses reference 2. An unmarked file uses reference 3. The number immediately before the suffix gives the maximum step in ns. The high-reference files omit the zero error of the reference winding itself.
- Keep charge, voltage and pulse checks with the five signed margins. A negative margin means that the response missed the target even when the run reached its stop time.

## Human check
Open each result and check its pulse count, 0.0009 s stop, gate voltages, primary difference and smallest signed margin. Do not use a peak from an unfinished run.

Use the following replay combinations. Run all four original cases at 10 and 5 ns. Use reference 2 for 783, 781 and fullH. Use reference 3 for 780H, 780L and fullL. Run fullH at both step sizes. Run fullL at 10 ns for comparison with the matching receiver result.
