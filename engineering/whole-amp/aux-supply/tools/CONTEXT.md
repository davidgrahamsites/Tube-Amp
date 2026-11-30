# Auxiliary supply factories
Owner: Renegade integration. Inputs: current source/native CAD and a pinned Git baseline.
Process: correct_c212.py --apply refuses changed baseline source files and makes only its declared C212 fields. Verification is a separate read-only step. No automatic regeneration of hand-edited sheets or layouts.
Outputs: ../results evidence and the explicitly authorized native correction.
Human check: inspect all changed fields and retained release holds before accepting the checkpoint.

Current envelope route: screen_envelope.py reads ../envelope-contract.json and guarded circuit topology, runs the existing ngspice adapter and writes conditional raw-supply results. check_envelope.py audits evidence and rejects corruptions; screen_bleeder.py reruns three candidate cases through that same model. Run with the native KiCad Python; no native CAD mutation.

Preload route: integrate_preload.py is a one-time baseline-guarded native addition; check_preload.py independently verifies delta, package and bounds. screen_adopted_preload.py reuses only the raw-model evaluate interface, writes ../results/preload and includes the R215 current. Original envelope remains immutable historical evidence; its generator refuses a source that includes R215. Shared syntax inspection comes from ../../tools/native_sexpr.py.

Current load route: calculate_loads.py owns source-bound load arithmetic; screen_cold_loads.py uses its load() interface and the existing raw-model evaluate() interface to run cold relay loads with R215, recording rectifier/capacitor RMS and peak currents. check_loads.py independently audits the matrix, current accounting, numerical refinement, historical comparison and negative controls. Run the simulation with native KiCad Python; arithmetic/checking uses system Python. Outputs replace ../results/loads, leaving historical results unchanged. No native CAD mutation.

Transformer option route: screen_transformer_candidates.py reads ../transformer-candidates.json and reuses evaluate() without editing the historical engine; it applies actual primary ratios, the proposed U4 limit and each candidate's current rating. check_transformer_candidates.py audits matrix coverage/scaling and deliberately rejects selection claims. Products remain in ../results/transformer-candidates and do not replace adopted-circuit evidence.

Hold-up route: hold_up_screen.py reads the explicit hold-up contract, reuses the rectifier deck/runtime and load arithmetic, and writes results/hold-up/screen.json. hold_up_comparison.py changes only the reference transformer's rating/resistance in a limited follow-up grid. check_hold_up.py uses independent closed-form capacitor discharge and divider arithmetic, checks input hashes and rejects corruptions; it also compares all22 native CAD files with the pinned baseline. Simulation uses KiCad Python; the audit uses system Python. Public acceptance and unqualified interfaces are in ../hold-up-review.md; no native write path exists here.

The U4 margin tool compares regulator arrangements. The cutoff-load cooling runner applies the selected arrangement to the joint guard and switch load. Use the HTML report for the installed check.

The relay-loss-window tool starts from the loaded rectifier ripple trough. It reports time to loss of regulator input headroom on abrupt secondary loss.

CB-022. bridge_charger_load.py compares high and low charge current on the two raw rails. Run again with --limited to check bounded input current, idle and charge states across line, load and capacitor tolerance. Compare the cold input trough and separate thermal maxima with the linked report.

Use --nichicon with bridge_charger_load.py for the 10,000 µF capacitor series-resistance sensitivity. Measure ESR, ripple current and low-line trough on the installed assembly.

Run charger_current_limit.py with KiCad Python for the 115 mA charger trial. Inspect both raw troughs and the highest junction temperature for each capacitor and transformer pairing.

cold_reservoir.py compares the 0.6 s window with 2.4 s and 3.6 s records. Check drift between adjacent windows, the trough on each rail and worst junction temperature.

rail_power_budget.py compares four LGU bank sizes at separate raw-rail current limits. The --refine option repeats the limiting four-can cases from its stored sweep at 6 s.

schottky_bridge.py fits the ST forward test points and replays the limiting reservoir cases. cascade_heat.py measures currents in those cases and checks U4 and U5 voltage and heat for two resistor tolerance bands.

logic_heatsink.py reuses the two contact-resistance temperature records to recover per-regulator watts and checks them against every CB-045 thermal case. It uses only the stored cascade-heat.json receipt.

CB-096/097. raw_monitor_load.py replays the nine limiting transformer cases with four rectifier curves and the new 5 V burden. monitor_u4_margin.py uses those raw waveforms and branch currents to compare 7.5 Ω with 7.8 Ω. Verify the lowest U4 pin voltage and the installed sink temperatures.

CB-108. split_regulator_sinks.py reconstructs each original junction from the CB-097 cases and compares the shared sink with a dedicated U4 sink. The JSON records each thermal transfer assumption; compare actual installed base temperatures and wattage at the four tabs.

CB-110. u4_current_limit.py uses the installed Analog Devices LT3086 model and the CB-097 source envelopes. Compare the chip output current with short-path current and check recovered rail voltage in each completed trace. The 26.920 V case holds an idle reservoir peak under expansion load.

CB-111. u4_thermal_trip.py compares the same U4 model under persistent short with shutdown held, released or inactive. Compare the sensor threshold margins, neighboring heat and off-pin voltage against the exact TI and Analog Devices data sheets. The imposed shutdown command checks only the actuator.

CB-112/113. u4_cutoff_veto.py couples the U4 output to the raw-fed relay-driver bus and the unheld rail detectors. Check both forced-enable cases and the final LED current crossing. veto_supply_load.py replays the prior rectifier matrix with separate raw and regulated loads using KiCad Python. Inspect the lowest regulator inputs and the split-sink temperature estimate.

CB-114. Run u4_rearm.py with the unmodified TI SBOMBT5 tlv9022.lib file. Read both latch states before and after the fixture pulse. Check the routing of a held ARM clock as qualification returns. Run veto_supply_load.py --bus-witness with KiCad Python for the updated supply allocation.

CB-115. regulator_joints.py reads the CB-114 load replay. It checks every baseline temperature before changing the two sink resistances and two installed joints. Compare the pad-only and combined rows against the 97 °C trial target. The layer sums use reference-temperature material data and assumed joint area and film thickness.

CB-116. Run held_logic_reset.py with TI’s TPS3808G01_TRANS.lib from SLIM038. Inspect the reference-load controls before using any delay. Check the held ARM state after a power cycle and a sense-pin fault. Run veto_supply_load.py --held-reset with KiCad Python to replay the added current.

CB-117. Run held_driver_feed.py with the TI SNVMAW3 LM317L_TRANS.LIB file. Compare stored charge with the measured LED charge for a command asserted 3 ms after rail collapse. A depleted bus reading alone cannot establish LED extinction.

CB-118. Run relay_base_clamp.py with TI SBVM551 TPS3701_TRANS.LIB. Check startup peak and integrated LED charge, delayed false commands and positive fault controls. Run veto_supply_load.py --base-clamp with KiCad Python. Compare the 20, 18 and 19.1 ohm U5 feeds and both cooling assemblies.

CB-119. relay_emitter_permit.py takes the same TI library as relay_base_clamp.py. Compare the two positions with the command initially high and initially low. Check clear-edge charge, the voltage across the gate oxide under a short, and the final current after each failed device.

CB-120. driver_reservoir_discharge.py uses the same TI detector model to compare three input discharge paths. Inspect LED current and integrated charge for a transistor short at 0, 0.1, 1 and 3 ms. Run veto_supply_load.py --drain-bleed in KiCad Python for the permanent 10 kohm option. Check the three U4 feed choices against supply and heat limits.

CB-121. relay_pulse_reference.py takes the TI TPS3701 library and exports all 16 passive-discharge short waveforms from the CB-120 driver deck. Compare integrated current and peak in the receipt against the retained trial. Group CSV points by raw voltage, temperature and short delay.

CB-122. Run dual_relay_load.py with TPS3701_TRANS.LIB and LM317L_TRANS.LIB in that order. Check both enabled channels and the section 5.6 reference-voltage operating conditions. relay_pulse_reference.py --feed 330 exports the selected fixture pulses; its default preserves the CB-121 390 ohm comparison.

CB-139–142. Run reservoir_delivery.py, reservoir_transformer.py, bank_winding_margin.py, bank_start_surge.py and trench_bridge_feed.py for the remote bank, winding, turn-on and rectifier trials. Run bank_copper_network.py with KiCad Python after a routing change, then routed_bank_feed.py for the loaded replay. Compare circuit minima with 16 V, 17.5 V magnitude and 13 V and the hottest regulator with 97 °C. bank_heat_limit.py checks the nearly lossless current path that sets the highest U4 temperature.

CB-143. Run winding_connector_feed.py after verifying the two-port winding trial and the bank copper. Check both the hot supply with conditioned contacts and the separate near-zero-resistance heating case.

CB-144. Run bank_foil_geometry.py with KiCad Python and the native PowerControl PCB plus a temporary JSON output. Run bank_foil_resistance.py with NumPy, SciPy and Shapely for each grid. Use 70 µm foil, 20 µm plating and 0.20, 0.15, 0.10 mm grids. Use 55 µm foil, 15 µm plating and 0.10, 0.075, 0.05 mm grids. Use 100 °C for both. Pass those six JSONs to trench_foil_feed.py, then run trench_foil_surge.py and trench_rectifier_heat.py. Compare the analytic strip check, matrix refinements, voltage floors, heat and surge.

CB-145. Run repacked_bank_feed.py on the saved repacked-bank-copper.json and run feed_terminal_fault.py with the normal ngspice Python environment. Check the largest connector loss case against 13 V and the worst feed short against each resistor rating.

CB-146. Run protected_bank_feed.py for the separate loaded floor and nearly lossless heat limits. Run protected_input_short.py for the piecewise current-limited input fault. Check heat at the fuse and the resistor pair individually. The idealised cutoff cannot establish real switch stress or reset behavior.

CB-147. Run fused_bank_feed.py against the active keyed-bridge-foil export and the CB-145 mesh. Run fused_bank_faults.py for per-rail charging current and full capacitor discharge sensitivities. Run electronic_fuse_startup.py with LTspice and its LT3086 model, then regulator_bare_tab.py. Check the U4 floor, the worst junction estimate and the current through each fuse independently.

CB-148. Run dual_cutoff_feed.py for the loaded rail and dual_cutoff_startup.py for independent enable ramps, each single failed-short switch and the U4-input fault-energy bounds. Inspect current on the failed path separately from the current-limited path.

CB-169. Use check_u4_foldback.py with --group screen, sensitivity or lowline and a new --output path. Install the two hash-matched Analog Devices models first. Compare both startup profiles and the 22 Ω fault with the direct short.

CB-171. check_u4_bus_start.py adds the remote capacitor, harness and relays to the original and foldback regulators. check_u4_uv_latch.py adds the supply-side supervisor and optional TI shunt model. Run single and repeated fault suites separately.

CB-178. check_u4_pulse_memory.py replays common or split timing channels with --topology and --output. It checks the LT3086, TL431 and BAV199 model hashes. Cut the common shutdown connection to verify that a detector indication by itself cannot establish interruption.

CB-179. Use check_u4_independent_shutdown.py --output FILE to run both shutdown paths in LTspice. Use --verify FILE to check each saved deck and expected response.

CB-179 restart follow-up. check_u4_restart.py --output FILE runs the prescribed raw-rail cycles after the B trip. Use --verify FILE to check deck hashes and loaded, tripped and restored states.
