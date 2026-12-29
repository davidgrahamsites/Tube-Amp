# T05-H feedback layout

The return board designer owns one isolated layout for the U1B feedback change. Keep all power, grounding and protection decisions with the corresponding circuit owner.

## Inputs

Use the [held G parent](../revision-g/CONTEXT.md), [U1B electrical overlay](../feedback-trial/CONTEXT.md), [stability results](../stability-review/index.html) and China item records. Keep the original G study unchanged.

## Process

Use plan_h.py to specify the parts, connections, routes and mounting positions. Use project_h.py to assemble the twenty native pages in a private carrier-h work folder. Use the KiCad CLI to export the XML netlist and run all ERC severities. Check the netlist against the single intended old-pin change and six added pins. Use KiCad Python and the validated G board helpers for the drawing. Check the saved board, plots and schematic parity.

## Outputs

Review the [calculation and check records](evidence/CONTEXT.md). This trial carries no approval to purchase, fabricate, connect or energize the circuit.

## Human check

Follow EQMID from U1 pin 7. Verify R219 returns to pin 6. Follow the single FB via to R220. Follow C148 to the existing U1 ground via. Check paste openings and the separate start, step response, noise and heat holds.

## Rebuild and verify

Use Python with assertions. The working directory must be a separate carrier-h folder outside the project. Pass its absolute path as the second argument to project_h.py after prepare or read.

1. Run project_h.py prepare with that directory. Export the XML netlist as request.xml. Run the KiCad CLI schematic rules check with all severities as erc.json. Export the 20 schematic SVGs to pages.
2. Run project_h.py read with that directory. Run native_h.py with KiCad Python and that directory. Refill and save the board through KiCad CLI DRC. Include schematic parity, all track errors and all severities. Write drc.json.
3. Run readback_h.py in KiCad Python with the work path. Export the two outer copper, mask and paste layers as six black-and-white SVGs. Omit the border and keep drill shapes at zero. Run windows_h.py with the work path in the thermal Python environment.
4. Use seal_h.py --check for the stored set. Use seal_h.py --replay followed by the KiCad CLI and KiCad Python executable paths to verify the stored files in a temporary folder. It removes the temporary copy. The one-time installation command rejects replacement.
5. Run feedback_check.py --check for the algebra. Run check_h.cjs for the local [board finder](index.html#board) with the reader dependencies. The browser must stay headless. The H reader reuses the G reader logic and loads only H geometry.
