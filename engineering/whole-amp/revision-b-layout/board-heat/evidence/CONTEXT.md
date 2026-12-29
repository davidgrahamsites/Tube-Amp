# Board field evidence

The thermal model owner records source identities, conditions and conservation checks.

## Inputs
Use [the calculation procedure](../CONTEXT.md). Confirm the installed board hash before opening a grid file.

## Process
Compare the power geometry against the actual KiCad coordinates. Check every disconnected pin against its own reference. Read assigned currents separately from resistance probes. Verify the signed matrices and the full-plane solution.

## Outputs
Keep the audited geometry, stack, changed ports, reference plane and calculation summaries here. Keep large thermal fields outside the project.

## Human check
Locate the H4 coordinate and both internal slots in the [installed project](../../boards-review/power/PowerControl_B.kicad_pro). Review each returned current sign. Treat lead conductance, cooling and temperature as estimated until measured.
