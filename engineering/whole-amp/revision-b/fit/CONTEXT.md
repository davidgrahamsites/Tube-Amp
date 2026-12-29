# Cabinet, controls and service access

Owner: Mechanical integration. Test upper and lower equipment envelopes against the received cabinet. Preserve every PCB file.

## Inputs
Read the cabinet register, the saved tool study, the 30 current [panel contacts](../evidence/panel-ends.json) and the assembly records cited by each check.

## Process
Use Python 3 to run panel_fit.py. Keep physical measurements apart from assumed envelopes. Compare the proposed panel with the original before recommending a change.

## Outputs
Write only comparison records and reader figures under [evidence](../evidence/). Keep the source measurements, the existing mechanical register, PCB geometry and all manufacturing files unchanged.

## Human check
Read the control shaft from the front. Check the end nearest the wooden edge and the adjacent pot below. Try removal through the real opening with all parts disconnected and cold.

## Run the fit checks

Run `python3 -B panel_fit.py`, then `python3 -B panel_tails.py`. Run `python3 -B plate_art.py` for the two [control views](../controls.html). Compare the 30 terminations with [the current wire schedule](../harness.html). Do not assume the projected leads are the length of the installed harness.

Run `python3 -B envelopes.py`, then `python3 -B cabinet.py`. The first file checks the distance calculations. The second reads the frozen files through `cabinet_data.py` and compares the cabinet options. Run `python3 -B tube_fit.py` for the row tests and `python3 -B cabinet_art.py` for the [rear and depth views](../cabinet.html). Use NumPy for the tube sweep. Check the initial tray clash independently of the lower equipment and tube gauges. Keep 155 mm to the upper cover separate from 160 mm to the edge.

## Check tool access

Run `python3 -B service.py` from this folder with sexpdata installed. The read-only adapter `access_geometry.py` reads the three reference board files. Compare the SHA-256 values with the review. Run `python3 -B service_art.py` for the [projection view](../service.html). Use the 62 bare pad labels only as circuit references. Check the actual hardware on both faces and include all future plug bodies. Verify the 2 mm trial allowance separately from electrical spacing. No shape or drill file is an output.

## Include the speaker adapter

Use `adapter_limits.py` with cabinet.json and the existing fit register. Compare both square hypotheses and the full ring with the measured opening. Read [the gauge](../speaker-fit.html#trial). Confirm 0.45 mm inside for a 10 mm hardware projection with 0.5 mm offset. Check zero lip allowance at a 5.12 mm total front stack. The eight-hole pitch is a trial only.
