# Tube amplifier methods

Owner: circuit workflow.

## Inputs
A stage schematic, the signal and load at its boundaries, applicable device curves, and the operating condition for the decision. For placement, include the board revision, selected parts and harness drawing.

## Process
Open the method named by the parent SKILL.md. Match the circuit topology and operating region before substituting values. Use the lesson links to inspect the original examples.

## Outputs
A repeatable calculation or test with named nodes, units, assumptions and an observable. Keep project-specific numbers and run evidence in the project.

## Human check
Calculate the load seen by one output valve with its partner cut off. Confirm that the turns ratio uses half the primary winding in that case. For [transformer coupling](transformer-coupling.md), reverse one simulated winding and check the sign at the feedback summing point. For the [layout method](pcb-current-loops.md), follow one relay coil with the driver on and then off. Check where the current returns in each state.

Use [measurement checks](measurement-checks.md) for an unexpected return level. Check whether the result changes with probe capacitance. For a release pulse, identify the first conducting path and the last contact to settle.
