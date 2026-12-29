# Heat flow in the B1 assembly

Owner: Electrical loss and board heat analysis.

## Inputs
Use the saved B1 layout, the Revision B model inputs, the measured geometry from KiCad, and the local LoopViz checkout. Keep vendor models outside the project.

## Process
Recover the warm circuits first. Resolve each electrical reference once. Keep the operating state and each sensitivity trial separate. Transfer the heat inputs to the board and sink model. Check energy and grid dependence. Resolve individual package metrics in semiconductors.py. Use bridge_tab.py for the four rectifier tabs. Keep the wet output stress sweeps in wet_jobs.py and wet_levels.py separate from the normal load. Keep temporary solver files outside the project.

## Outputs
Write source and path data to ../evidence. Use the heat reader for the result. Keep waveform caches in scratch space.

## Human check
Match R17 to the measured model voltage drop. Check the two board faces and both heat sink groups. Flag every missing load or cooling path. Do not rely on the trial for hardware release.

## Check Drive and the wet control

Use the split_stack.py board adapter, split_load.py branch model and split_study.py trial sweep for the two resistors. Check the four lead contacts. Keep the distributed background fixed. Apply wet_tone.py in a private folder for the settled wet control comparison. Match signals and load states before comparing processors.

## Separate steady heat and inrush

Read the saved bridge row and its exact circuit hash in bridge_reverse.py. Use the original 6 s run. Compare reverse voltage over the final 200 ms. Keep the maximum 10 ms current integral separate from the first 100 ms integral. Check the zero crossings and the time of the first sample. A zero-phase start gives no worst-case inrush guarantee.

## Resolve output heater loads

Run heater_profiles.py with the private warm input folder. Use heater_link.py for the load model and heater_wire.py for the continuous limits. Rebuild the profile table after adding a whole-amplifier waveform. Recheck both calculations with --check. Run test_heater_heat.py for the independent node equations. Confirm that the 235.4 V low indication excludes bypass and the 198 V case retains the complete wire budget. Keep the power winding, each branch and its midpoint distinct.

## Replay the extra return current

Run carrier_supply.py against the private heat folder. Run carrier_limits.py and repeat with --check. It must recover the old supply deck by restoring only the positive ramp endpoint. Compare the 198 V minimum and 132 V heating cases with [the supply study](../u6/index.html). Keep the extra regulator load separate from the raw branch loads.

## Check the J1109 trial

Read [the isolated Power study](../mating/index.html). Use plug_stack.py to replay the patch outside the project. It calls plug_planes.py with KiCad Python. Compare the refilled planes with the stored copper. Use plug_bodies.py for the two-lead heat paths. Use plug_heat.py for paired old and plug runs. Inspect the temperatures at D3 through D6 and J1109 at the same grid pitch and drive level. Never copy the trial grids over the three B1 grids.

## Compare the wider diode copper

Run spread_stack.py with the private thermal folder after the spread replay and its own current extraction. Use spread_heat.py with the same cooling, signal, pitch and diode case arguments as plug_heat.py. Run plug_review.py, then use --check. Compare all 108 rows and the two-face hashes in [the study](../evidence/plug-study.json). Confirm C30 is the hot pad on the wider 0.5 mm grid at 242 V in Drive. Do not infer a capacitor case temperature from a pad.

## Compare the two ground windows

Build the clearance stack with relief_mesh.py. Verify the eight transferred products with relief_heat.py. Compare the scaled diode case at 1 and 0.5 mm. Check the pad temperatures and return loss. Keep this trial separate from the B1 and wider copper results.

Run can_paths.py and can_load.py against the stored scaled cases. Solve the revised Power pair with relief_cans.py. Check the leakage limits with can_limits.py. Inspect the pressure relief path and the actual part before selecting C29 or C30.

Use wet_host.py for the host, wet_matrix.py for the two ports and wet_joined.py to reconnect them. Keep the earlier AC results. Confirm the final change in wet ratio and the sign of both current columns. The owner tests a separate loose transformer.

## Main circular openings

Use vent_mesh.py on the review project, native survey and audit. Reconstruct the circles at their native centers and compare them with the LoopViz edge polygons. Count four new plated pads separately from the two unplated openings. Use --check to verify the 2, 1 and 0.5 mm heat grids. Do not infer gas capacity or airflow from the remaining area.

## Coupled review board simulation

Use review_stack.py for the two Main geometry choices, revised Power stack and baseline Reverb. Use review_ports.py to split the DR_P3 current equally on the two physical branches and retain the B_PRE aggregate once. Use review_heat.py with the board cache and a named load. Inspect both paired Drive resistors, C141, D3 through D6 and R503. The output covers 432 physical land groups, front and back fields and signed layer flow. Check the source hashes, residuals and total heat balance with --check. Treat the 2 mm run as a coarse control. For the original B1 bridge use bridge_mean.py and bridge_slope.py. Keep the constant-current and local-slope questions separate.

## Compare the wider board set

Use review_stack.py for board identities, review_ports.py for the split trace and review_heat.py for the network. Read [the results](../review-heat.html). Run review_heat.py with the thermal cache board subfolder and wide:target:0.5:102,102-drive-64,325-drive-64,325-drive-128,453-drive-64:nominal. Repeat for shielded and 1 mm. Check 325-drive-64:thin,close separately on both grids and in both modes. Add --check for saved results. Use wet_review.py with the same folder and --check to compare the reverb histories. Keep air exchange fixed when reading the effect of the openings.

## Lead path and supply allowance

Use lead_law.py for the conductance sweep. Run lead_ports.py with the thermal cache board folder and target:2 target:1 shielded:1 target:0.5 shielded:0.5. Repeat with --check. Compare each limiting path against the full system in [the lead study](../lead-heat.html). Run carrier_35.py with the board folder and repeat with --check. Match all eight pilot rows before reading the 464 supply cases. Leave the original current allowance in force.

## Match physical part inputs

Run review_sources.py with the board cache folder. Repeat with --check. Read identical electrical conditions under both cooling choices. Compare every part with its board and check both resistor pairs against the source currents. For the [first map extension](../review-heat.html), run the same four wide groups with 102-quiet-64,102-half-64,325-quiet-64,325-half-64,325-clean-64,453-quiet-64,453-half-64,325,453 on the nominal mount. Keep the auxiliary load type explicit.

## Extend the line and idle comparisons

Use review_cases.py for the seven high U4 reference indices, earlier rows 325 and 453 and the three idle cases. Apply 187,251,134,315,379,443,325-fine,0-quiet-64,272-quiet-64,400-quiet-64 to the four nominal wide groups. Run review_heat.py with the board cache and repeat with --check. Check [the circuit table](../review-heat.html#sheet-study). Use carrier_35.py separately for the 336 added load circuits. Repeat with --check. Check the raw input and both heat paths on case 102.

## Independent reservoir cooling

Use review_can_ports.py for both cooling choices and both pitches. Run can_review.py and then can_sides.py. Repeat each with --check. Read [the comparison](../reservoir-heat.html). Keep the 105 °C external reference separate from internal temperature and service life.
