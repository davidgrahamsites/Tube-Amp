# Placement and verification factories

Owner: Renegade prototype integration.

Inputs: Current native source boards, the sourced film package, CB-122 driver and feed values, ../chassis.json and KiCad 10 with NumPy.

Process: Run place.py EMPTY_DIRECTORY with KiCad Python. packing.py checks projected copper and component boxes. relay_channels.py defines the two CB-122 driver cells. legends.py positions references. Run check_layout.py, check_chassis.py and draw_layout.py in order on the saved candidates. The initial placement factory does not reproduce CB-124 copper. Edit the saved native board for routing. reverb_routing.py audits the local paths and accepted residuals. Run check_reverb_spacing.py to test both voltage rules on temporary boards. Set KICAD_CLI and KICAD10_FOOTPRINT_DIR to override the macOS defaults.

Outputs: Native placements in the requested empty folder or refreshed evidence under ../review/.

Human check: Compare the three loaded boards with the package sources and inspect the placement drawing against actual assembly constraints.

CB-125 adds the recovered-port and header pin checks. check_reverb_spacing.py applies the separate 4 mm surface comparison and exercises each functional rule on disposable boards.

At CB-126 check_reverb_spacing.py tests the active three-net 4 mm surface rule with a native coupon, locates its minimum and runs the historical four-net test. Use compare_reverb_routes.py PRIOR_BOARD CURRENT_BOARD with Shapely 2 to compare copper geometry.

CB-127 uses header_fit.py inside check_chassis.py to project native JR1/JR5 pin rows and conservative plug bodies into tray coordinates. It also measures the closest pad boxes between the two horizontal boards where either net has a high-voltage rule.

CB-128. Run check_main_capture.py with KiCad Python to compare the Main XML netlist to every placed pad. Run check_pedal_loop.py to regenerate the nominal loaded jack cases with ngspice. The saved native schematic owns the circuit.

CB-130. copper_paths.py measures native pad-to-pad copper lengths for both Main and Reverb. check_chassis.py verifies the nominal board edge and proposed support reserves. Run check_pedal_headroom.py SIC_MODEL US1G_MODEL with the same hashed vendor models as the common-buffer checks.

CB-144. anode_links.py verifies the anode copper and the off-pad via. check_layout.py stores the anode checks including a scratch DRC cut control. check_power_capture.py compares all 17 rectifier schematic pins with the board.

CB-147. check_keyed_entry.py verifies both header pin maps, legends, current paths and both possible mated overhangs. check_layout.py and check_power_capture.py select checks by actual board entry. For keyed boards export_bridge_copper.py exports landed copper polygons, and check_bank_receptacle.py records both plug envelope directions.

CB-133 on Main. main_selector.py states the selector parts, the K2 pin map, each moved pad net and the nets that still lack copper. check_layout.py, check_main_capture.py, check_pedal_loop.py and check_chassis.py read it and select their checks from the actual board or netlist. check_pedal_loop.py refuses a netlist that is neither the CB-131 single divider nor the CB-133 selector, and lists each normal-level case outside 6.40 to 6.60 V. Set RENEGADE_LAYOUT to another three-board-layout folder to check an earlier checkout in place. Give check_pedal_loop.py SCHEMATIC RECEIPT for another schematic. check_send_spacing.py applies to the single-divider board only.

CB-152. check_selector_gain.py uses the Main netlist and check_pedal_loop.simulate to compare both 1.18 MΩ bias resistors with the previous 1 MΩ pair. It also varies the six upper resistors to test the gain budget at 85 °C.

CB-153. check_pa_feedback_cap.py SIC_MODEL US1G_MODEL sweeps C923 leakage, loss and capacitance. check_main_capture.py checks the four native coupling-capacitor fields and three KiCad package drawings. The 22 µF package is a feedback trial pending the startup and loss-of-rail replay.

CB-154. Run check_pa_entry_fit.py using KiCad Python. It reads Main, the rail terminal footprint and support reserves, then compares fixed-board sites with a positive control that omits C801 in memory.

CB-155. control_routes.py reads the 5 V, ground, reset and clock paths during check_layout.py. It disconnects the channel clock in memory to verify the negative control. Distances to R804 use the footprint fabrication outlines.

CB-156. main_selector.py follows both poles of the channel relay, the two coil paths and the jack ground on the native Main board. It removes a via and reverses the flyback diode on temporary copies. check_chassis.py uses the finite copper length and width of each straight trace at the circular support reserves. The right support shift tests the clean-send route.

CB-157. control_routes.py checks the regulator feed and switch paths, the face of both reset pull-ups, the tolerance on their body separation and the clearance to other drilled pads. draw_layout.py distinguishes parts mounted on the back.

CB-158. check_pending_packages.py exports the Main schematic and checks each assigned, unplaced footprint against the actual Main design rules on its own temporary board. check_pa_bias_rating.py compares the R922 resistor options at normal bias and with the lower arm shorted.

CB-159. check_pa_rail_loss.py SIC_MODEL US1G_MODEL compares charge stored in three PA feedback networks, forces two rail falls, and opens the source to the local capacitor bank. Check both input pins and compare the four physical reservoir values with the Main netlist.

CB-160. control_routes.py checks Q1/Q2 gate, drain and local source copper against the named connector and diode pads. It reports the outstanding regulated ground and 12 V paths separately. The driver routing receipt records the cut-trace and shorted-coil controls.

CB-161. control_routes.py measures the joined coil supply and return paths, calculates copper voltage drop under the stated loads and identifies remaining 12 V pads outside JC001’s copper. Compare the pad names and the U4 bypass locations before building.

CB-162. check_pa_input_clamps.py uses the existing loaded return model and checksum-verified SiC, US1G and BAV199 model files. Supply those files in that order. Compare per-pin, differential and audio results in review/pa-input-clamps.json.

CB-163. control_routes.py checks both cable pads, panel inputs, clamp polarities, bias supply and ground returns against named switch pins. Inspect the post-filter lengths and actual harness path alongside the open-net and short counts.

CB-164. Run check_mixer_capacitors.py with the verified SiC, US1G and BAV199 model files. Compare the hot PA output, protected receiver node, independent receiver fixture and mute faults separately. check_pending_packages.py verifies both native pin nets and removes the C928 slot on a disposable copy.

CB-165. preamp_routes.py verifies thirteen connections across nine named preamp nets on Main. Inspect the remote K1 pins separately and keep all HV spacing active when moving the relay.

CB-166. check_mute_resolution.py compares 1, 0.5 and 0.25 ns on the identical hot B-bank quiet fault. A stopped solver produces no peak. Compare each grade against 0.700 V before accepting a change.

CB-167. check_mica_bank.py uses ngspice and LTspice for identical mica fault conditions with the selected damping. check_mica_bank_regulator.py uses the vendor LT1763 survivor model. check_bank_resistor_faults.py measures all nine external resistors per bank under three fault locations. Compare pulse energy, current in the actual short and final voltage separately.

CB-168. check_mica_bank.py separates the shared mixer return and coupling from bulk-branch inductance. Compare the 4 nH controls by deck hash. check_bank_resistor_faults.py includes the upper current-limit case and unbalanced ceramic capacities.

CB-169. control_routes.py checks that both bypass capacitor returns reach U5 and that every assigned +12 V pad reaches the supply trunk.

CB-170. check_receiver_sweep.py replays every unique reference setting for one frequency sweep or tone set. Use a separate output for each grade and study type. check_pending_packages.py reinstates the older 1206 pads and removes the mica slot as independent fault controls.

CB-172. check_switch_capture.py compares the current pin map, values, packages and leaf identities of the switch-input sheet with the board. check_layout.py confirms the four replacement headers and control_routes.py traces their signal and return copper.

CB-173. check_mixer_return_geometry.py applies the extracted two-port return to the charged-bank fixture. Run the replay, sites, resolution and routing sets. The optional extended endpoint retains the original 15 µs measurement interval.

CB-174. aux_rail_copper.py reads a parent and candidate native board. It checks each physical pad group, restores the parent text by removing added copper, and cuts four independent copies to test the new terminal pairs.

CB-175. check_control_root.py exports the complete working hierarchy, checks ordinary ERC, then compares referenced board footprints, symbol identities, values, assigned packages and every represented pin group.

CB-176. switch_ring_geometry.py refines the midpoint integration of saved bridge tracks and switch-return loops. switch_ring.py replays the two board geometries and six Schmitt input capacitances in LTspice. Pass the geometry receipt and an output path. Check layout measures each filter pin-to-resistor and ground-to-U1 path.

CB-177. check_control_root compares full schematic paths, physical pad membership and ERC. check_keyed_entry accepts the two entry headers in their standalone or captured location.

CB-180. check_main_fit_trial.py uses KiCad Python and kicad-cli to verify the complete reference set, laminate, protected copper and design rules for the saved placement. Run with --output FILE to write its receipt.

CB-181. check_pa_bank_stack.py reads the two native footprints, C12 placement and the proposed tray. Check the four lead centres and the total height at each underside position.

CB-182. check_pa_hold_up.py reuses the loaded PA fixture and the silicon-carbide, US1G and BAV199 models. Compare common-mode headroom at and above 20 V with the full trace.

CB-207: check_control_root.py compares each electrical reference against the native PCB. --report-missing-links reports empty R801/R802 instance paths, while --report-open-erc records the remaining optical interface findings. The default strict check rejects both conditions.

CB-215, CB-216, CB-218 and CB-219. Run check_pa_mute_edges.py, check_pa_port_bleed.py, check_pa_pin_mute_timing.py and check_grounded_pa_guard.py with the UJ3N065080K3S, US1G, BAV199 and MMBT5401 SPICE models in that order. They write JSON under whole-amp/simulation. Compare receiver voltage before and after mute and the PA limits at both pins. All four operate on simulation decks.

CB-451. Run check_ground_layer_feasibility.py with KiCad’s bundled Python to count the open connections by net with KiCad DRC. It uses temporary DRC outputs and checks each frozen file against placement-checks.json. Inspect the published board-specific counts in ../review/ground-layer-feasibility.json.

CB-457. Run check_pedal_header_lands.py with KiCad Python. It varies four lands in memory, measures foreign copper on the two existing layers and writes a receipt without saving a board.
