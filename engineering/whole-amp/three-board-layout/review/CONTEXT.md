# Placement evidence

Owner: Renegade prototype integration.

Inputs: ../boards/, ../chassis.json and the read-only factories in ../tools/.

Process: Run check_layout.py, check_chassis.py and draw_layout.py with KiCad Python.

Outputs: placement-checks.json, tray-checks.json, placement.svg and independent-review.json. The latter records the external review and its disposition.

Human check: Compare the hash and open-item counts against the boards. Check the restricted rear plug and the minimum clearance on Main.

CB-124: reverb-spacing-controls.json records deliberate native-rule faults. reverb-copper.svg is the native front/back plot. Open layout.html in the parent folder for the seven outstanding connections. The trial comparison and Claude review dispositions are in reverb-routing-review.json.

CB-125 uses placement-checks.json for the current editable route, reverb-spacing-controls.json for all five rule tests and the supplemental creepage findings, and dry-interface-review.json for component data and review disposition. reverb-copper.svg shows the current board.

CB-126 records route geometry, unchanged pin maps and review dispositions in reverb-surface-review.json. reverb-spacing-controls.json holds the current native coupon and the separate four-net findings.

CB-127 refreshes tray-checks.json and placement.svg. GMSTB_approach records body limits at the socket mouth and candidate Main obstructions. These are nominal layout calculations.

CB-128. main-effects-loop.pdf is a screen export of the four new Main sheets. main-capture.json records the native schematic and PCB comparison. pedal-loop-checks.json records simulated jack states, fixtures and limitations.

CB-130. pedal-headroom.json records the hot loaded-receiver sine sweep with solver attempts. Use placement-checks.json for copper continuity and tray-checks.json for construction-circle margins.

CB-144. The trench-prefixed receipts apply to the active four-rectifier PCB. The earlier bank and rectifier copper receipts remain inputs to their original simulations.

CB-145. Recreate the connector trial in a temporary file. From this directory run `gzip -dc bank-connector-trial.patch.gz | patch -s -o /tmp/renegade-cb145.kicad_pcb ../boards/Renegade_PowerControl.kicad_pcb` on the CB-144 board from commit 680c59e. Verify SHA-256 c8d1be98189325ef02d23c70523a35e4555a090316daf4f26a9c6080e2d788af. Compare JC021 and JC022 with bank-connector-trial.json. Keep the active board and its sheets together.

CB-147. The keyed outputs describe the current 5+2 power interface. The exact Phoenix mated section supports orientation A. trench-placement-checks.json preserves the early four-diode trial. The main-send-space receipt is an independent fixed-geometry screen. U900 has no adopted placement.

CB-168. mica-bank-layout-faults.json contains the LTspice charged-bank corners, mounting and shared return sweeps plus the independent ngspice return results. bank-resistor-faults.json covers both charger limits. Identify the exact short location before interpreting the current or resistor power.

CB-169. output-bypass-copper.json records the Power and Control bypass paths, preserved native connections, board hashes and ten deliberate faults.

CB-170. mixer-mica-receiver.json identifies the two Main schematic packages, the gain and fault studies, and the extracted return geometry. Decompress mica-receiver-5pct.ndjson.gz to inspect all keyed receiver runs.

CB-172. switch-port-layout.json records the copper migration, mating envelopes, fitted-part order codes and the estimated rectifier pickup. switch-port-capture.json and switch-ports.svg show the independent sheet read-back. Check actual grip and switch noise on the installed prototype.

CB-173. mixer-return-geometry.json gives the five-part local geometry relative to the C929 ground pin, signed site cases, remote return controls and solver resolution. receiver-companion-1pct.ndjson.gz records the companion-grade tones and bank disturbances.

CB-174. aux-rail-copper.json records the CB-174 board hashes, four new connections, voltage-drop assumptions, independent geometry measurements and one broken-track control per connection.

CB-175. power-control-root.json records the native pin comparison and coverage of the working Power and Control hierarchy. power-control-root-review.json records strict footprint-filter findings and independent corruption tests.

CB-176. switch-ring-geometry.json records the old and new switch paths, board hashes, field model, recomputed inductance, return drops and native continuity. switch-ring-faults.json records 48 LTspice ramp and ringing tests. Review peak-to-peak voltage alongside the number of output transitions.

CB-177. u5-supply-capture.json records the manufacturer pin check, source links, preserved geometry, six fault controls and unresolved parity findings.

prototype-progress.json compares versioned three-board KiCad routing counts with the Main placement trials. Check the reference list and board hash when comparing checkpoints.

CB-180. main-fit-trial.kicad_pcb is a rejected, editable Main placement. Open main-fit-trial.json for the eleven parked references, exact native DRC and copper retention. Use the project rules when reviewing this board.

CB-181. pa-bank-stack.json contains the project height and lead checks. pa-bank-split-peer.json records the independent grid search and the four native lead findings.

CB-182. pa-hold-up.json records 20 return-stage supply faults. Check direct pin collapse separately from loss of the feed before the local diode.

CB-206. power-supply-sheet-review.json records the coverage change, protected board hashes and 13-sheet print/HTML check. The current Power and Control reading copy includes the restored rectifier, reservoir, filters and heater reference.

CB-207 publishes every numbered Power and Control pad on the 17-sheet HTML and print PDF. power-control-electrical-coverage.json records the prior component comparison and unchanged board hashes. Open sheet 14 and trace the protection diodes into CTRL_RAW.

The Main, Power and Control, and effects-loop HTML readers embed all 40 native schematic sheets on black. Check their current PDF hashes, visible wires, labels and enlarged views with the engineering reader tools.

[Four-layer ground option](four-layer-ground-option.svg) is a conceptual board cross-section. Compare the plated ground, signal and high-voltage leads with the active rules and the [board comparison](../layout.html#ground-layer-option). The drawing illustrates connections and insulation openings without specifying fabrication dimensions.

CB-451. ground-layer-feasibility.json records the fresh open connections by named net on the frozen boards and the four undersized rings found while checking all 219 plated component pads on Power and Control. Reproduce with ../tools/check_ground_layer_feasibility.py. Compare each total with placement-checks.json and keep PA_LOCAL_RETURN distinct from circuit GND.

CB-457. pedal-header-lands.json records the as-drawn and proposed pad sizes and actual neighboring copper. pedal-header-lands.svg compares the two pin pairs to the same scale. Check the agreed finished holes, pin fit and solder joints on a sample.
