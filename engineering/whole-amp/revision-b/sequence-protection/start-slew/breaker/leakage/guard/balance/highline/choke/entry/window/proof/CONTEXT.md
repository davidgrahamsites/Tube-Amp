# Pre-start resistance comparison

T06 owns the test model. The candidate must act before the existing start sequence.

## Inputs
Use the [selected timing](../CONTEXT.md), the original voltage channel limits, the 193D drawing corners, the B1 rectifier and the two-channel supply reset. Keep the primary inhibited and both permits low. Use the isolated source only as a test port in simulation.

## Process
Compare a floating, current-limited two-level source across CHARGE and MAIN. Use a zero reading before and after the test. Require independent evidence that the source, sensing and command channels are fresh. Apply the original voltage-channel error budget. Check faults separately from healthy runs.

## Outputs
Save the modeled traces as extrema and case identities. Check the circuit text against each hash. Keep formulas and conclusions in the engineering reader. The result cannot certify an isolated source or an actual interlock.

## Human check
Compare a single bypassed resistor with an intact path using opposing tolerances. Check a stuck relay before applying any power in the model. Keep dielectric, backfeed, controller, thermal and real fault behavior on hold.
