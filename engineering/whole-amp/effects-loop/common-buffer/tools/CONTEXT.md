# Headroom comparison factories
Owner: integration. Inputs: ../contract.json and existing full-circuit fixture. Process: generate decks, bounded SPICE workers, independent metric audit. Outputs: ../results. Human check: inspect the explicit clipping equation and compare results at equal stimulus. No active CAD writes.

composite_return.py owns the CB-002 standalone experiment. It reads composite-return.json, writes bounded per-case decks/receipts, and calls the existing spice_runtime adapter. Stable parameters stay outside results. No current native circuit is synthesized from this experiment.

operating_point.py owns CB-003 numerical initialization comparisons, importing only the existing CB-002 deck factory and runtime. audit_operating_point.py independently checks saved DC/AC data; original CB-002 products stay unchanged. Read ../operating-point.json for case selection and limits.

output_heat.py owns the CB-004 ideal load/thermal calculation. Read output-heat.json; write the same-name result. It does not select components, run SPICE or mutate native CAD.

CB-007. supply_trial.py builds the pass-stage surrogate and joins the guarded return. supply_loop.py tests compensation. supply_mute.py tests startup with the manufacturer signal models. optical_mute.py tests switching feedthrough. supply_faults.py owns passive fault and thermal models. supply_detector.py uses the archived TI LM2903B model for independent hard trip. supply_sequence.py checks control priority. supply_aux.py applies both mute budgets to the existing auxiliary model. audit_supply.py checks independent limits, evidence and native preservation.

CB-008. sudden_guard.py owns the delay network and fast shunt fault fixture. guard_detector.py computes local crossings. guard_slew.py tests pin and output fall times and ripple. guard_injection.py tests gate displacement. guard_audio.py drives the integrated load. guard_handover.py and guard_sustained.py cover the longer time scales. Run audit_sudden.py after refreshing the receipts. Compare the intact circuit and failed controls before carrying a timing budget to the bench.

The cutoff guard model owns part data and its two-terminal netlist. The fault fixtures apply independent load, switching and sequencing faults. The guarded-cutoff runner writes the CB-010 receipt. The relay-margin tool checks the DC switch correction against that receipt.

CB-011. The local reservoir bounds minimum capacitance and startup. The assembled-return runner shares the protected supply with the audio macro. The two shunt studies use that fixed network to check bias and nonlinear capacitance. Run audit_gain_cutoff.py against the JSON receipts, then compare the actual pair, installed switch timing and the guarded cabinet with the report.

CB-012 uses shunt_curve.py and qualify_shunt_curve.py to convert the IXYS plot to differential charge and test the silicon mute. CB-013 uses sic_shunt.py and qualify_sic_shunt.py. Supply a local copy of the linked UnitedSiC model with the recorded hash. Run each group (audio, switching, faults) in a fresh KiCad Python process. Inspect partial transients, terminal gate voltage, gain, distortion and switching peaks.

For the revised delay network use retuned_shunt.py with audio and arrival, sic_pair_window.py and sic_audio_tolerance.py with the model path and --revised, then sic_signal_levels.py and sic_distortion_controls.py with the model path. The factories report each threshold or passive corner and tag the fixed-capacitance control. Inspect the receiver distortion and gate pulse together.

steered_bias.py and qualify_steered_bias.py add the actual divider and a behavioral steering diode to both fixtures. floating_driver_budget.py independently sweeps regulator and undervoltage thresholds. Run the electrical factories with the cached hash-checked SiC model.

receiver_filter.py inserts a local mixer filter. qualify_receiver_filter.py tests it against listening levels, quiet faults and playing faults. burst_memory.py checks a separate source-bias trial after a finite burst. Each runner accepts the archived SiC model path as its only argument. Inspect the stop time and the pre-command voltage before accepting a peak.

bridge_shunt.py owns the four-diode bridge. qualify_bridge.py compares audio, supply shorts and signed faults. bridge_burst.py reuses the finite-burst fixture to compare the same post-note switching window. The capacitor assumption and the charge sensitivity remain explicit in the receipts.

bridge_reservoir.py disconnects the charger and tests the charged bank through optical handover. qualify_bridge.py with --reserve repeats the quiet and audio tests at 2.0 V. The bank calculation uses assumed series inductance for each branch and a separate common mounting inductance. Compare the voltage at the bridge against bulk capacitor voltage.

CB-020. Use dual_bridge.py for the second independent circuit, qualify_dual_bridge.py for pre-existing shorts and live_bias_short.py for a short applied to a charged capacitor bank. Compare both signs of coupling between the local fault and mixer return loops.

CB-021–023. vendor_bridge.py reads two SHA-checked models, with the SiC file and the Diodes US1G file as its two arguments. low_cap_charger.py and charger_burst.py take the same arguments. Check the nonlinear audio, both independently commanded legs, the charged-short trace and the pulse following the end of a note.

CB-024–026. discharge_paths.py tests resistor damping. bridge_settling.py checks the bleed against both distortion and the post-note pulse. bridge_dc_load.py takes the Diodes model as its sole argument. single_survivor.py takes the SiC and rectifier model paths and tests loss of the remaining charger. Run audit_charger.py on the saved results.

Use selected_bridge.py for the combined component check and charge_ready.py for the threshold and local shorts. Both take the SiC and US1G model paths. Recheck the cold finite bank after a change to either detector arm.

Run ready_margin.py with the two vendor libraries for the 40.4 kΩ divider and expanded component range. Run bank_startup.py with the US1G model for ideal charge time and the remaining interval after the detector trips.

CB-032–038. charger_loss.py takes the US1G card. passive_blocker.py takes US1G and B340LA. regulator_bank.py takes the vendor LT1763 library and US1G. integrated_charger.py takes the SiC, US1G and LT1763 files in that order. Use the KiCad Python runtime for shared ngspice. Each LTspice run uses its own temporary folder. Run optical_ready.py and audit_charger_protection.py to verify the stored results.

regulated_island.py takes the SiC and US1G vendor card paths and tests both isolation barriers. ready_overvoltage.py verifies the two detector outputs and LED ballast.

bridge_pedestal.py takes the same two model paths and tests symmetric divider and arm changes against the failed 20 pF pair.

winding_damper.py takes the SiC and diode model paths. Use --qualify for all 164 signal and fault cases. terminal_capacitance.py uses the same paths on the undamped winding. Check quiet pulses against 0.700 V and finite-bank residuals against 1.000 V.

regulated_mixer.py takes the SiC, US1G and LT1763 model paths. loaded_audio_band.py, filter_balance.py and filter_faults.py take the SiC and US1G paths. Use --precision with filter_balance.py for the narrower component envelopes. Compare the two tones and both mute limits on the same component set.

CB-051–057. receiver_tolerances.py configures physical receiver elements. receiver_regulator_fault.py uses the LT1763, SiC and rectifier models. isolation_resistance.py and isolation_trade.py compare drive resistance in gain and switched tests. output_filter_shortlist.py retunes the local capacitor. output_resistor_heat.py takes the SiC card, diode card, feedback in ohms and local capacitance in pF. four_resistor_receiver.py takes band or faults, both device cards, and for faults the vendor LT1763 library. Compare saved excursions with the limits in the report.

CB-058–063. output_thermal_budget.py converts the 54 measured-in-simulation losses to thermal and resistor limits using the existing guard current and local energy. crossed_filter_search.py, drive_centering.py and winding_centering.py compare the two crossed cable/contact extremes before choosing a feedback value. winding_event_check.py uses the new winding data in the switched circuit. Check the material data, rail guard and closed-cover temperatures before using a placement.
