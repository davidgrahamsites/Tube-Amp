# Check every cable in the compact cabinet

The integration owner checks routes and spaces. The electrical contract stays in [the parent module](../CONTEXT.md). The moving checks use millimeters in the rear view.

## Inputs
Use the assembled cabinet, grouped pin records, [control points](controls.json) and eight fixed paths in [trunks.json](../../trunks.json). Keep the original board and case datums. Bring in the mated connectors and all installed components. Read both socket groups from the assembly calculation.

## Process
Build the cable corridors and terminal faces. Validate every endpoint. Convert the control points to cubic splines. Check the full curve, minimum bend, self-approach, other jackets and every surface. Compare the larger wire and the previous mains route as negative controls. Treat a fixed power pair on one support separately.

## Outputs
Keep the editable design here. Send receipts, route tables and close pairs to the [evidence folder](../evidence/CONTEXT.md). Use the [wiring report](../index.html) to interpret the limits.

## Reproduce the study
Use a Python environment with NumPy and SciPy. The reference run used the local thermal313 interpreter with one numerical thread. Use the KiCad interpreter only for the read-only board comparison. Run the cabinet and parent contact checks before checking the flexible paths. Use the comparison mode without --save to detect stale results. A different floating-point library can change the last digit of a recorded calculation.

Read [the run order](../index.html#checks). Use report.py for the original 144 flexible and eight fixed paths. Use contacts.py and verify_carrier.py for the entry and lead ends. Use bands.py and verify.py to check the wrapped base paths. Use verify_jumpers.py for [the extra heater links](jumpers.json), 305 additional comparisons and copper loss. The two added links do not replace any base path.

## Human check
Pick a cable. Trace both ends to the correct connector. Check cable size, wire order, strain relief, cover, clips, hot parts and access to each terminal. Keep all work at the study stage. Do not cut wire from these lengths.
