# Tube amplifier skill package

Owner: circuit workflow. This folder supplies the reusable tube amplifier design and simulation instructions.

Inputs: the design question, circuit and model identities, applicable published characteristics and test limits.
Process: maintain the routing in SKILL.md and the stage methods in references/. Install the same package under the user's Codex skills directory. Keep individual project runs and decisions in their engineering modules.
Outputs: a discoverable skill and its source links.
Human check: apply the pin-mapping step to two EL34 libraries and verify the screen connection against both declarations before accepting the substitution. For a layout review, use the [current-loop method](references/pcb-current-loops.md) to check whether a return detour on the board continues through a cable. Check the selected winding and load with the [coupling method](references/transformer-coupling.md).

When an instrument or switching time affects the result, apply the [measurement checks](references/measurement-checks.md). Compare the commanded change with the settled reading.
