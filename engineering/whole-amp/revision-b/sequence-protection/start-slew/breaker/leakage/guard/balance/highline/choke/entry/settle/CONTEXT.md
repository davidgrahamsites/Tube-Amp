# Delayed initial charge

The T06 startup model owns this comparison. Use [the earlier 400 ms trial](../CONTEXT.md) as the control. Keep the original two relay decisions at 1.5 s and 3 s.

## Inputs
Read the parallel B1 bank model, the charge shunt error limits and the Hammond 193D drawing sensitivity. Use the externally cached US1M model for the passive load trials. Check the model digest with check_screen_start_clamp.py before each solve.

## Process
Run one ngspice job per process with schedule.py. Request the first coil at 800 ms. Model motion after 6 ms. Prove the resistance change at 860 ms before the original requests. Run each family separately. Keep forced commands in diagnostic runs. Evaluate actual permission in time order. Regenerate the circuit and check its identity before accepting results.

## Outputs
Retain current reduced records in evidence. Keep decisions with [the choke report](../../index.html). Do not edit the released board or the bench record.

## Human check
Compare a cold, a muted and a loaded case at both nominal voltages. Inspect the earliest fault decision, the missing-pulse veto and a welded contact before the mains request. Check that power and temperature headroom include the proposed hardware. Physical release remains open.
