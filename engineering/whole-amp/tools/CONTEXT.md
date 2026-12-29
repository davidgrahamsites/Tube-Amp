# tools contract

Owner: Renegade integration agent. One job: hold stable generation, calculation and verification scripts for whole-amp.

## Inputs
Paths in this contract are project-root-relative unless named as local. Read `Renegade_Codex_Handoff.md`, `PROJECT_STATUS.md` and the parent folder contract. Local edit/evidence surfaces include `board_schematics.py`, `capture_boards.py`, `check_candidate_hf.py`, `check_candidate_mix.py`, `check_convergence.py`.

## Process
Check NATIVE_EDIT_GUARD and revision ownership before running generators. Historical tools must not overwrite native edits. Keep source inputs, stable scripts and run products identifiable by their registered roles. This contract adds navigation in place; it does not rerun, relocate or approve the existing design. New active runs belong in a revision module with separate tools, evidence and products.

## Outputs
The local files listed above and their children remain the module outputs. `brain/catalog/FILES.json` indexes their roles and hashes; `brain/materials/register.json` identifies the owning material route.

## Human check
Open the local output with its source/reference and confirm revision, unresolved limits and actual part or circuit identity before using it for the build. For native CAD, inspect the render and pin/geometry checks; for runs, inspect assumptions and logs.

Shared native inspection seam: `native_sexpr.py` preserves quoted atoms and exposes parse/children/field/fps/nets to scoped mutation and verification tools. It does not generate boards or own circuit decisions.

CB-195. Run check_grid_recovery.py and check_output_load_target.py with KiCad Python. Both use the checksum-verified HD-010 clean reference deck. Read the voltage, distortion, screen power and recovery results under ../simulation/. Compare the fine timestep and quiet-control results before using a drive level.

CB-196 and CB-197. check_loaded_return_mix.py builds the PA340, Reverb and loaded output circuit. check_return_mix_transfer.py excites the pedal and pickup ports independently. check_mix_equal_power.py matches the 6.6 kΩ cases at the speaker. check_normal_signal_chain.py exports the current Main schematic and inserts the native channel divider, buffer, contacts and return amplifier. Run each factory with KiCad Python and the UJ3N065080K3S and US1G source-model paths. Compare fixed-input and matched-output cases before interpreting distortion.

CB-198 through CB-201. check_audio_rail_currents.py captures the complete signal model at fixed supplies. check_main_winding_supply.py applies those currents to a warm transformer and rectifier. check_coupled_main_supply.py connects the native passive supply and six tubes and supports --match-power. compare_main_windings.py compares manufacturer winding data under identical loads. check_winding_at_rated_output.py repeats the coupled 25 W check with the 372JX reference. Use KiCad Python. Supply the UJ3N065080K3S and US1G model paths to the audio and coupled factories. Read each resulting JSON under simulation.

Use check_winding_at_rated_output.py --line-corners for the four coupled 25 W line cases. Run check_low_line_distortion.py against that output for the two low-line 5% crossings.

CB-203–205. Run check_output_operating_points.py and match_output_operating_points.py with KiCad Python and the same two device-model paths as CB-201. Failed deep-drive runs retry with a finer step and higher iteration allowance. check_jj_el34_transfer.py takes the pinned official JJ PDF and the KiCad Python executable. Use a Python with PyMuPDF to read the chart. check_return_paths.py reads the three PCBs and two schematic sources and measures the centre-tap and reservoir currents. Inspect both supply coverage and matched-output conditions.

check_spring_pickup_budget.py uses the CB-196 coupled mixer fixture to check the pickup signal needed for 1% and 10% wet voltage at MIX_OUT. Compare the opposite-phase fundamental voltages in spring-pickup-budget.json.

CB-213, CB-214, CB-217 and CB-220. check_return_swing_budget.py compares the native channel with three coupled controls. replay_return_overload.py replays its captured J4 cycle. check_pa_supply_span.py checks the fault-charge integral against stored transients. check_pa_feed_window.py applies the resulting resistance bounds to the loaded regulator. Inspect the waveforms, time window and lower PA supply connection in simulation/return-swing-review.html.

CB-221 and CB-222. check_screen_ceiling.py and check_screen_bias_window.py use the six-tube 372JX fixture. They preserve current drawn from the unregulated supply while imposing a ceiling upstream of the two screen resistors. Compare tube currents and resistor and regulator power in both time windows.

CB-223 through CB-233. The check_screen_tracking_bias, check_mixer_limiter, check_bias_shunt, check_limiter_transfer, check_el34_cathode_feedback, check_segmented_bias_shunt and check_cathode_current_limit Python factories test one change at a time. check_heater_references, check_split_heater_envelope and check_split_heater_drive recover tube-by-tube terminal voltages from the coupled model. check_limited_output_range compares both mains selections at matched power and at intermediate overload levels.

CB-234 through CB-241 add the cathode branch fault, heater settling, clean overload recovery, spare winding replay, rectifier leakage, capacitor rating and charging-current factories. CB-236’s auxiliary rail replay belongs to aux-supply/tools.

CB-242 through CB-247. check_combined_amp_heaters and check_combined_rated_power join the six-tube signal path and both heater supplies. check_heater_start_surge and check_heater_precharge isolate empty-bank charging. check_cathode_open_cap and check_cathode_clamp retain partial fault waveforms and independent static model checks.

CB-248 through CB-255. check_output_shutdown and check_center_tap_detector simulate disconnection and sense the center-tap return. check_sampled_trip, check_latched_drive_mute and check_fast_cathode_trip exercise independent measurement and contact timing. check_el34_heater_ballast bounds the warm switched ballast. check_rectifier_choke and check_playing_bursts compare rectifier current and the response to specified note lengths.

CB-256 through CB-262. check_winding_trip_cycles and check_mute_contact_transfer check playing response. check_choke_rated_power matches the choke trials. check_ht_precharge and check_ht_start_window test empty banks. check_screen_start_clamp and check_screen_clamp_playing use the US1M manufacturer model.

CB-263 through CB-270. check_guard_rated_power adjusts only the input to match 25 W. check_ht_precharge owns the switching fixture. check_ht_restart, check_ht_staged_restart, check_ht_restart_margin, check_ht_bypass_contacts, check_ht_muted_restart, check_ht_restart_shutdown and check_ht_voltage_permit own the successive test matrices. Confirm contact time relative to mains restoration and compare each load case with its stated threshold.

CB-271. check_start_detector_window.py applies AMC3330 and divider error allowances to saved cycle peaks. Compare the open input and half-gain faults separately.

Charge-check factories use the centre-tap shunt waveforms from check_ht_precharge.py. Run check_charge_winding_permit.py with the existing protected model, then check_charge_agreement.py with the same model and check_charge_front_end.py for part thresholds. Check both healthy starts and blocked cases in the HTML review.

CB-280 and CB-281 use check_bypass_coil_release.py and check_bypass_release_clamp.py for the held coil rail and clamp comparison. CB-282 and CB-283 use check_bypass_short_outage.py and check_short_outage_trip.py with the existing SHA-checked US1M model. Check both the early and late winding thresholds on the 20 ms dropout.

CB-284 through CB-289 use check_heater_loss_window.py for part corners and check_main_loss_latch.py for the loaded heater waveform. check_charge_rearm.py checks fresh frames. check_short_outage_rearm.py runs the two physical restart stages. check_stuck_polarity_release.py and check_rectified_loss_backup.py test a stuck sign and the separate rectified pickup. Supply simulations take the SHA-checked US1M model. Verify the 20 ms warm interruption against the held-contact control.

CB-290 and CB-292 use check_primary_make.py for the cold switching sensitivity and check_primary_disconnect_pair.py for the separate loaded interruption model. Supply the SHA-checked US1M model. Compare both welded cases to either single weld.

CB-293/294 exercise start proof and suppressed primary opening. CB-295–300 bound screen pass heat, test loaded dropout, compare transient compensation and check independent screen-dump timing and drive. CB-301–304 use the SHA-checked TI average model for return-ratio sweeps. Compare the failed collector compensation with the 100 Ω emitter and 47 Ω output-capacitor damping case. The average model and the transient reference model have separate input files and scopes.

For CB-305/307 use check_loaded_screen_supply.py with the vendor diode models and select 2200 or 1800 Ω. check_screen_transition.py owns the TL431LI DC and transient handover fixture, including incomplete traces. check_screen_feed_guard.py owns the step fault and resistor corner calculations. check_screen_dump_energy.py owns post-isolation energy and rebound. Check the 198 V comparison and the slow two-feed fault case when changing either resistor.

CB-310 and CB-311 use check_loaded_trip_response.py and check_loaded_trip_actions.py to compare winding and tube detection with actual shutdown in the warm model. CB-313 check_inlet_fuses.py reads both startup engines. CB-314 check_pa_dump_return.py tests three reverse paths. CB-315/316 use check_receiver_trip_backup.py and check_return_series_trip.py to exercise the existing dry contacts. CB-317 check_screen_resistor_parts.py checks the catalogue resistor corners. Use the same pinned model files as CB-307 for the audio replays and the pinned US1M for the supply fixtures. Compare the failed mixer-mute control with the series-open result.

CB-318 check_screen_feed_tolerance.py matches the 1 kHz fundamental to 25 W at the four independent R41/R42 corners in each mains setting. Compare the final two windows of each 4.8 s run.

CB-319 check_winding_sensor_margin.py replays the fixed 268 mA trip against all three true winding sections. It calculates the input pole, sinc-cubed decimation and two-sided error envelope before comparing the signals on the same timebase.

CB-320 check_mains_selector.py solves the coupled primary-voltage constraints and traces both ends of each fuse for a two-position selector concept. Inspect the named legal settings, the all-open state and a bridge between opposite throws.

CB-321 check_startup_shunt_limits.py reuses the independent analog threshold and voltage-current agreement calculations on 108 retained start profiles. Compare the normal and wider peak-reading allowances for the second bypass.

CB-322/323 use check_return_contact_drive.py and check_return_drive_release.py. Trace JM905 pins 1–6. Compare the shorted receiver sink with both feed and sink shorted. The semiconductor output contacts have separate timings.

CB-324 check_filtered_return_trip.py uses the existing six-tube trip fixture and substitutes the native-valued PA return filter. Compare the 1 kHz dry-contact failures against the 150 mA moving mean. CB-325 check_selector_part.py reads the numbered CA10 contacts and applies the winding solver. At 120 V, losing one parallel winding can leave nominal terminal voltage.

CB-326 check_reverb_trip_shunt.py adds the existing final K3 wet contact to the same loaded dry-contact faults. CB-327 check_reverb_coil_release.py tests the Q2 gate, the original K3 coil supply and two parallel flyback paths. Compare the assigned contact delays in the tube circuit with the separate electrical and mechanical timing assumptions.

CB-328 through CB-331 use check_wet_output_heat.py for recovery-stage heat, check_reverb_flyback.py for coil decay, check_damped_reverb_trip.py for loaded bounce replays, and check_reverb_driver_margin.py for the proposed transistor. Compare the wet resistor under forced drive with its local temperature rating. Check the installed K3 release and stored-charge envelope against the 25 ms limit.

CB-332 uses check_wet_resistor_part.py for R616 package, fault and mixer calculations. Run check_wet_resistor_buffer.py against both TI op-amp sections. Run check_wet_resistor_trip.py with the four model files used by CB-330. Compare the 25 ms fault replay with the fine-step result and check the 450 V early-supply sensitivity separately.

CB-333 through CB-339. Run check_early_rail_start.py with the pinned US1M model, then check_mixer_fault_paths.py, check_mixer_capacitor_fault.py and check_mixer_working_voltage.py. Run check_preamp_local_cut.py with the same US1M file, then check_preamp_cut_driver.py and check_control_supply_total.py. Inspect both mains settings and all accessory loads. Compare the stuck switch with the opened local switch, and the one-cycle mixer voltage with the part’s continuous rating.

CB-340 uses check_preamp_run_permit.py to check three supervisor thresholds, the held supply and the positive-edge rearm sequence. Test a request held across fault release as well as a new edge.

CB-341 through CB-343. Run check_preamp_guard_audio.py with the four pinned CB-318 model files for the original raw-fed monitor. Read the fine result at the same input drive as the worst coarse run. check_control_supply_inrush.py takes the manufacturer's LRS-50-24 model report and checks its hash before extracting the trace. check_preamp_monitor_feed.py reuses HD-012's powered comparator fixture to compare three 27 kΩ resistors with the original feed. The LED current identifies trip and reset in a powered monitor with its output-sense voltage imposed by the fixture.

CB-344, CB-345 and CB-347 use the same check_preamp_guard_audio.py entry point. Use `--monitor-supply control` for the load-removal comparison. Use `--monitor-supply independent` for the two raw and auxiliary detectors with their actual divider loads. Add `--mains-range` for the four nominal and high-line points. Compare the 198 V result at both time steps, then check speaker power and distortion at all six mains voltages.

For CB-346, pass the same four model files and then `rated` or `overload` to check_preamp_winding_margin.py. Run both groups before check_preamp_winding_threshold.py. Read the smallest healthy-current, overload-current and isolation-time margins together. Check the limit of the fast channel independently.

For CB-348, run check_preamp_restart.py with standard Python. It reads the two reservoir connections, the original reset bound and the local switch charge allowance. Compare the diagnostic peak from the closed-form and trapezoidal solutions. Review the separate continuous-low bound before specifying a restart timer.

Run check_winding_calibration.py for CB-349. It reads CB-319 and CB-346. Compare the new sample-wise current bounds, the reported post-solder error budget and the earlier guaranteed trip time before using the 275 mA setting.

For CB-350, give check_preamp_winding_margin.py the same four models and the group mains. Run check_protected_mains_output.py to combine those four runs with the two earlier low-line cases. For CB-351, run check_preamp_restart_time.py. Compare the shared software fault with the separate hardware counter column.

CB-352 through CB-356. Run `check_preamp_low_sense.py` for the two physical discharge pickups. Run `check_preamp_monitor_ready.py` for the original monitor, its powered LM2903B fixture, the new loads and the allowed reference window. Give `check_preamp_winding_margin.py` the same four CB-350 model paths and `restart`, then run `check_protected_mains_output.py --restart` to read the matched speaker output at both preload limits. `check_preamp_detector_regulation.py` reads the HD-007 regulator factory with the HD-009 42.2 kΩ programming value. `check_preamp_restart_capture.py` checks short veto pulses and two-clock recovery. Compare the weakest rated audio case, lowest regulator output current and narrowest loaded reset margin before reusing a result.

CB-357 through CB-360. The mains-clear calculator reads the previous winding-loss signals. The cold-sequence calculator feeds the actual precharge and threshold models. The inlet-fault calculator compares the selected fuse families to transformer copper. Run `OPENBLAS_NUM_THREADS=1 python3 engineering/whole-amp/tools/check_preamp_monitor_release.py` at the project root. The CB-360 fixture checks the CB-353 deck hashes, preserves the failing diagnostic and checks all powered release and persistent-fault cases. Read the [handoff](../../../plans/renegade-working-prototype/new-chat-handoff.html#resume) before running it. Verify completed time and the physical fault state before accepting results.

Run `check_output_tap_interface.py` for the CB-361 selector trace and two small-signal response models. Compare the netlist pins, impedance ratios and independent SPICE results before changing the transformer interface.

For CB-362, run `check_output_copper_drive.py SIC US1G BAV199 US1M` with the same four vendor model files as CB-354. Confirm both native circuit hashes before comparing the original and candidate winding losses. Read 100 ms of PI and EL34 drive at matched 8 Ω load power.

For CB-363, first run `check_rated_loop_levels.py SIC US1G BAV US1M` to recover the port and rail voltages at the matched 198 V low-line condition. Then run `check_channel_loop_envelope.py SIC US1G BAV` for the native channel/control response and independent PA340 replay. Compare the return jack, low-voltage stage and loaded receiver with the rated replay.

CB-364 uses the same four manufacturer model files as CB-362. Run `check_output_idle_point.py` before `check_output_load_response.py`. Compare the held idle operating point against the powered model, then verify per-frequency complex speaker impedance and the real-power calculation. Use `check_speaker_resonance_load.py` with the same four source files for the powered 82.4, 94 and 110 Hz comparisons. Check complex terminal impedance against the passive network and inspect both time windows.

CB-365. Run `check_speaker_impedance_band.py PLOT` with the recorded public impedance plot. `check_hammond_feedback_windings.py` owns the passive model fitting and literal terminal check. Run `check_candidate_feedback.py SIC US1G BAV US1M` for the original compensation, then `check_feedback_alternatives.py` with the same model files for the comparisons. Check the closed-loop response and both independent feedback probes.

CB-366. `check_hot_bias_margin.py SIC US1G BAV US1M` tests two points on the existing bias trimmer against the hot output model. Check matched 25 W power, distortion, supply currents and device dissipation before any design change.

CB-367. Run `check_feedback_decay.py SIC US1G BAV US1M`. Check the original deck hashes, two time steps, quiet source after turnoff and the independent complex load-transfer prediction.

CB-368. Run `check_hot_rated_protection.py SIC US1G BAV US1M` to check matched hot output with the calibrated winding detector at both low mains. Add `--idle` for all six silent cases. Use `--nominal-high` for the other four loaded cases. After interruption, `--nominal-high --resume` verifies the saved deck hashes and calibrated results before running missing cases.

CB-369. Run `check_hot_output_curve.py SIC US1G BAV US1M --mains 198` against the matched CB-368 receipt. Use 220 for the nominal 50 Hz supply after its matched case is available. The drive staircase retains the powered circuit across levels. Check the original 25 W deck hash, the final two 100 ms windows per level, all observed 1% and 5% distortion crossings and the return to the initial drive. When the primary sweep misses the 1% crossing below its lowest drive, add `--low-drive` to replay only that region and verify the common 2 mV point. If distortion rises at 1 mV and still exceeds 1%, use `--resolve-minimum` to sample below 1 mV and between 2 and 3 mV with 0.6 s plateaus and the same final two-window checks. The 680 kΩ protection trial and strong externally driven RETURN test have their own evidence.

CB-370. Run `check_hot_feedback_envelope.py SIC US1G BAV US1M` after the six idle cases. The passive winding check owns its calibration. Run it before the valve decks. Compare the two feedback configurations against the same calibrated hot winding, check reduced-model plate current against powered idle, and report Presence response at 5, 10 and 20 kHz. Add `--tolerance` to exercise the four feedback capacitor tolerance corners.

CB-371. Run `check_powered_output_selector.py SIC US1G BAV US1M` to drive matched 4, 8 and 16 Ω loads from the same guitar input. Compare the literal 8 Ω selector against CB-368. Check real power, the fixed 4 Ω feedback lead and both calibrated winding thresholds. The 25 W target applies to 8 Ω.

T04. Run `python3 audit_amplifier_envelope.py` to compare the saved output and local receiver models without another transient solve. Check the six loaded mains inputs, all three speaker positions, feedback margin and voltage-rise exceptions, both channels, overload, and the four distortion thresholds. The 1 dB compression marker uses the observed 2 mV input as its reference. A missing distortion bracket stays empty. The ordered plan owns milestone sign-off.

CB-372. Run `check_pa_feed_negative_budget.py` to compare the four positive-feed pairs with the saved CB-220 loaded controls and CB-105 late-cutoff waveform. CB-373 uses `check_pa_reserve_window.py SIC US1G BAV PNP` to exercise the resulting local negative-supply range in the PA input-clamp circuit. Check individual pins and receiver quiet motion, including the imposed zero-span fault.

CB-374. Run `check_pa_tracking_response.py SIC US1G BAV PNP` to compare clamp tracking at the weak local negative source. The three unchanged control decks must reproduce the preceding faults. Read peak and final individual-pin excess, lower margin and receiver motion together.

CB-375. Run `check_pa_buffered_tracking.py SIC US1G BAV PNP` to test the added PNP base-current sink at the CB-373 source endpoints. Compare each row with its recorded CB-373 deck hash. Check the completion flag and all 11 cases before deciding the trial.

CB-376. Run `check_pa_input_transfer.py SIC US1G BAV PNP`. The terminal rail and differential diodes stay on the IC side. Compare disconnection, shunting and their combination at the same mute delay. Read the exact two supply voltages, peak and final input voltages, stored feedback voltage and receiver motion. The grounded two-case comparison has no auxiliary reserve on the PA lower pin.

CB-377. Run `check_pa_transfer_excursion.py SIC US1G BAV PNP`. Reproduce the five CB-376 transfer decks and their full-window metrics. At the lower excursion check whether the switch command has finished and sum the pin-to-reference and reference-to-PA− voltage differences.

CB-378. Run `check_transformer_return.py SIC US1G`. Compare voltage drive with current injection at the installed port. Check the high-winding load and both ends of the strong-signal envelope before using a turns ratio.

CB-382. Run `check_domestic_return_windings.py` to compare Mable’s published winding data with the same receiver port. Read the driven-winding copper limit as a bound under the reported inductance scenario.

CB-383. Run `check_return_bridge_waveform.py SIC US1G`, then `plot_return_bridge.py`. Compare the integrated averaged bridge with the independent port solution, rated sine, and native clipped waveform. CB-384 uses `check_return_ideal_correction.py` to invert the measured transfer. Check real power, drive voltage, idle allowance and whether the fixed gain intervals overlap.

CB-385. Run `check_return_output_feedback.py SIC US1G` to compare the native bridge with two receiver-feedback laws and compute the driven-winding copper limit. CB-386 uses `check_1608a_return_drive.py SIC US1G` to compare both Hammond inductance projections at three upper sine endpoints and four native clipped targets, with integrated ngspice controls.

CB-387. Run `check_return_equalizer.py SIC US1G TLV9152` with the TI model listed in the receipt. Check the fixed component values, loaded transfer, four clipped references and both incremental rail currents. CB-388 uses `check_return_driver_candidates.py` to compare the 20 and 28 dB driver inputs and hot switch-loss allowances at the same three upper JR1 targets.

CB-389. Run `check_ragin_cajun_load.py SIC US1G BAV US1M`. Reproduce the CB-364 resistor deck, then compare the Eminence free-air load at four bass frequencies. Verify complex impedance and real power separately.

CB-390 and CB-391. Run `check_return_bridge_pulse.py SIC US1G`, then `check_return_fault_detection.py SIC US1G TLV9152`. Use the model revisions recorded in the pulse and fixed-filter receipts. Compare both time steps and separate command onset, voltage recognition and peak receiver movement.

CB-392. Run `check_return_pulse_qualifier.py SIC US1G TLV9152` after the timing check. Check bridge demand, centered pulse widths, timer endpoints and four quiet receiver cases with the stated external delay.

CB-393. Run `compare_spring_tube_send.py` to compare the original 600R-1 send with Carvin drawing 30-77101 rev C at the same source and load. Verify the coil current fundamental, total RMS and distortion for both time steps.

CB-394. Run `check_return_mode_current.py TI_APPLICATION_NOTE_PDF` using TI SLOA238A. Check the channel-off data and supply pins in table 3 before adding the analog supply allowance. For CB-396, run `check_return_choke_timing.py SIC US1G` with the models identified in CB-390. Compare both polarities at 8 and 12 µH in each bridge leg.

CB-397. Run check_return_bridge_detector.py SIC US1G, then check_return_detector_inputs.py and check_return_timer_control.py SIC US1G. Compare the 228 ns quiet crossing with a fault launched after an opposite-polarity pulse. CB-398 uses check_return_common_carrier.py SIC US1G to compare common and differential carrier excitation.

CB-399. Use `return_playing_stimulus.py` for the common 400 kHz carrier history and the 82.5 kΩ detector delay. `check_return_playing_level.py` measures the normal 20 kHz receiver fundamental. `check_return_playing_matrix.py` runs both fault polarities at four audio phases with two widths and checks numerical convergence. `check_return_playing_shunts.py` observes the individual clamp paths and command edges. Each factory takes the same SiC and bridge-diode model files as CB-390.

CB-400. `check_return_equalizer_trim.py` takes the CB-387 SiC, rectifier and TLV9152 models. It measures the integrated pedal-to-receiver response before and after the 82 pF to 91 pF capacitor trial.

CB-400 overload. Run `check_return_equalizer_overload.py` with the same three models to compare the recorded 5 kHz clipped jack waveform against the four reference circuits at identical phase. Open `../simulation/return-equalizer-overload.json` for the signed samples, averaged output power and resolution comparison.

CB-401. Run `check_return_timer_startup.py` for startup, short-pulse and independent-permission transitions. Run `check_return_startup_receiver.py` with the CB-390 SiC and diode models to replay the four previously failed playing conditions with the revised timing.

CB-404 and CB-406. Run `check_return_revised_faults.py` with the original SiC and diode model files and a scratch directory to complete the revised playing matrix. Run `check_return_gate_endpoints.py` with the same files to probe each gate relative to its source at the steady bias endpoints from CB-405. Compare the saved gate extrema and receiver residual across time steps.

CB-412. Run `check_return_island_loss.py` with the original SiC JFET and diode library files. Compare the two time steps and the no-command control at JR1.

CB-414. Run `check_return_low_bias_audio.py` with the original SiC and diode libraries. Compare the fundamental at each bias and added leakage conductance to the existing 20 kHz level window.

CB-415 and CB-416. Run `check_return_pedal_pwm.py` and `check_return_jack_transfer.py` with the SiC JFET, US1G diode and TLV9152 model paths in that order. The first checks the true pedal-to-PWM transfer and the 82 pF control. The second checks three zero-audio pedal DC levels and a fixed jack. Compare the JR1, PI and speaker peaks.

CB-417. Use `check_return_jack_mute.py` with the same three supplier libraries as CB-416. Compare the imposed held mute with PLAY release. Check every termination time before using a post-release peak.

CB-415 pulse spectrum. Run `return_pulse_spectrum.py` on the saved command samples to integrate the actual switching edges. Compare it to the uniformly sampled raw bridge and the separate filtered JR1 fundamental.

CB-418. Run `check_return_release_charge.py` followed by `refine_return_release_charge.py` with the three CB-415 libraries. Compare the held control and full-window extrema before using the refined release result.

CB-419–421. Run `check_return_bridge_mute.py`, `check_return_contact_order.py`, and then `check_return_pedal_settling.py` with the pinned SiC, US1G and TLV9152 model paths. Compare the enabled control against CB-416 before interpreting pin-12 mute. Review contact sequences in both directions. Check the reduced command circuit against the full receiver at 1 ms.

CB-422. Run `check_return_delayed_bridge.py` after CB-421. Compare the complete receiver at 1.0 and 2.4 s after J4 makes contact, at both maximum time steps. Compare each restart command with the separate front-end calculation.

CB-423 to CB-426. Run `check_return_playing_restart.py` with the three CB-422 models and a scratch directory. Compare each restored trace with its continuously enabled reference. Run `check_return_winding_loss.py` with the SiC and diode models and the Hammond 1608A sheet. For the loose jack, export the Main schematic using `kicad-cli sch export netlist --format kicadxml`, then supply the XML, top schematic and Cliff CL1160A sheet to `check_jack_contact_fixture.py`. Check the actual sleeve-normal connection and record contact order in both directions.

CB-427. Run `check_return_live_jack.py` with the three CB-422 models and a scratch directory. Compare four plug-motion phases at 1.35 V peak with continuously connected controls. Use `plot_return_playing_restart.py` for the separate CB-423 matched traces.

CB-429. Run `check_return_ready_capacitance.py` with the CB-415 SiC, diode and TLV9152 libraries. Verify the unmodified control matches CB-415 before adding capacitance to both floating sources.

CB-436 uses check_output_bias_loss.py with the CB-354 winding replay, CB-368 output conditions and the four vendor diode models. It writes quiet-input bias faults, detector crossings, primary-opening reruns and finer-step checks. plot_output_bias_loss.py reads the receipt to graph the two command paths and EL34 plate heating.

CB-437 uses check_grid_bias_hold.py to rebuild the six CB-436 decks, precondition the proposed grid reservoir and compare warm idle, original bias faults and matched-input audio. check_hold_component_faults.py reuses the circuit for the Diodes Inc. BAV199 model and faults in the added charging diode or capacitor. plot_grid_bias_hold.py reads the verified CB-436/437 time series.

check_hold_capacitor_branch.py places 100 kΩ in the capacitor leg and compares both 220 V mains extremes under five distinct faults. Its evidence stays in grid-bias-hold-branch.json.

check_hold_branch_rated.py tunes pickup amplitude on each mains setting and then applies the project’s complete 4.8 s, 25 W playback test to the BAV199 and 100 kΩ capacitor branch. Confirm matching tolerance, THD and both calibrated winding-current margins in grid-bias-hold-rated.json.

CB-438. bias_reserve_measurement.py bounds charge from four simultaneous signals. Run check_reserve_measurement_limits.py for known-capacitor cases, check_bias_reserve_proof.py for the warm coupled amp and check_reserve_start_sequence.py for the interlock. check_reserve_monitor_rated.py uses the same four device model paths as CB-437. plot_bias_reserve_proof.py draws the recorded terminals. Compare the measured current of the open element against the nominal trace.

CB-439. Supply the same four local model files as CB-438 to check_prebias_transfer.py, check_prebias_isolation.py and check_prebias_residual.py. The first replays the bias-only handoff, the second compares one and two blocking junctions, and the third measures coupled warm rail decay and passive bank balance. plot_independent_grid_bias.py reads the transfer and residual receipts. Compare a complete startup with a post-handoff short and check each socket voltage against its cathode.

CB-440. check_residual_monitor.py bounds signed channel errors and evaluates independent pickups. check_residual_start.py supplies their observations to the existing reserve and primary models. check_residual_decay.py extends the slow bank model and plot_residual_monitor.py renders its trace. Run check_residual_rated.py with the same four local device files as CB-439 to check the permanent loads at all six mains conditions. Compare a shared-pickup open with a single open and verify both the upper-capacitor difference and the winding-current margin.

CB-441. screen_return_filter_parts.py takes the three CB-400 device models and creates the 16-branch endpoint screen. return_filter_ports.py extracts the nominal AC multiport and updates branch admittances. check_return_filter_fitted.py takes the same models and --cache and replays the nominated assemblies to JR1. check_return_filter_adjustment.py compares per-assembly trim and thermal drift. plot_return_filter_parts.py reads the screen and replay receipts. Compare the unchanged CB-429 switched control and the three separate full-circuit AC controls before using an endpoint.

CB-442. check_return_filter_redesign.py takes the three CB-400 device models and tests four fitted low-drift assemblies against the strong-tone and loaded response limits. plot_return_filter_redesign.py plots the direct frequency sweeps. check_return_winding_test_loads.py uses the SiC and diode models to derive the two finite calibration loads and one independent check for a loose 1608A.

CB-443. check_return_upper_band.py directly compares the fitted filters and the loaded native reference at specified treble frequencies and refines the first deviation beyond +0.50 dB. check_return_gain_distribution.py compares the original dry, spring and V4 circuit with a 12:1 split and an ideal post-mix driver. Check the absolute grid range, the driver swing before its output resistor, and the delay-aligned clipping residual separately.

check_return_precision_playback.py directly replays the limiting precision filter sets through the switched bridge at two maximum steps and two switch-node capacitances. Compare its fresh nominal control with CB-429.

CB-444 and CB-445. Use `check_return_direct_isolation.py` to replay the PA340 rail-loss tests. Use `check_return_winding_forward.py` with the Hammond 1608A data sheet to compare forward and reverse winding drive. Use `reduce_return_winding_measurements.py` with a copy of the filled bench CSV. A blank worksheet has no readings.

CB-446. Run `check_return_passband.py` against the retained precision-filter circuits. Compare each trace with the original return from 20 Hz to each stated upper frequency. Use `plot_return_passband.py` for the graph. The [build decision](../simulation/return-swing-review.html#return-musical-band-decision) defines which differences matter for the electric combo. Use `check_return_fixed_parts_band.py` with the three CB-400 model files to compare the fixed 91 and 93.2 pF builds. Check the results against the saved whole-circuit runs and component limits.

## CB-448 guitar recordings and speaker power

Run [check_instrument_di_survey.py](check_instrument_di_survey.py) with the Fraunhofer guitar archive or its selected, extracted files. It verifies the 33 direct recording and annotation pairs, marks the quiet level and compares attack and late-window energy. Check the source path and pickup setting before assigning a trace to an instrument.

Run [check_instrument_power_transfer.py](check_instrument_power_transfer.py) with the four vendor models to rebuild the matched 4, 8 and 16 Ω results. The entry point calls [check_instrument_source_loading.py](check_instrument_source_loading.py) for the 8 Ω input-loading comparison. To read the saved curve with standard Python, pass `--calculate 8 15000 0.1`. The last argument is the voltage measured at the instrument jack in mV RMS. Compare the result with the independent constant-jack-voltage run and with the finite-drive result at 1 kHz.

[plot_instrument_pickup_power.py](plot_instrument_pickup_power.py) reads the guitar-recording and power receipts and draws the [report figure](../simulation/instrument-pickup-power.svg). Follow the [simulation contract](../simulation/CONTEXT.md#cb-448-guitar-recordings-and-speaker-power) for the report and its inputs.

## CB-447 spring switch and dry-level checks

[Small-signal checker](check_fixed_return_reverb_states.py) compares both settled spring relay positions. [Playing-level checker](check_return_spring_level.py) measures the dry and wet contributions at the mixer. Check the frequency, input level and switch position in the [return report](../simulation/return-swing-review.html#cb447).

## CB-449 direct return at power-down

[Shutdown checker](check_return_rail_sequence.py) reuses the loaded CB-444 circuit. Compare all supply pins and input pins through the five-second shutdown. The [shutdown graph factory](plot_return_rail_sequence.py) plots the stored readings for two passive supplies. Check the [canonical results](../simulation/return-rail-sequence.json) for the whole trace’s first reversal and the playing tests.

[Loose-winding current calculator](reduce_return_winding_capture.py) reads simultaneous low-winding and shunt voltages from a CSV trace. Add high-winding voltage for loss under a known parallel load. Follow the [physical measurement procedure](../../../docs/engineering-reader/prototype-checks.html#winding-current) and compare the first and last whole cycles before interpreting watts.

CB-452. check_return_rail_loss_retry.py rebuilds the original CB-449 PA340 shutdown case. Compare the five-second control runs, pin-voltage reversal and timestep failures in ../simulation/return-rail-loss-retry.json.

CB-454. reduce_return_winding_ratio.py accepts simultaneous low- and high-winding voltage traces and a same-source two-channel calibration. It reports corrected voltage gain and signed phase for one named load in the existing worksheet. Run reduce_return_winding_ratio_checks.py for the synthetic gain and phase comparisons and old-format current checks. The separate current and power reducer retains its shunt input. Use the procedure in ../../../docs/engineering-reader/prototype-checks.html#cb454.

CB-455. check_return_bridge_gain_trim.py compares the published bridge gain range with the 1 kHz effects-return target. It uses the earlier measured-parts filter limits to size an adjustment at U901. Read the [proposed circuit and both drive levels](../simulation/return-swing-review.html#cb455).

CB-456. check_speaker_selector_candidate.py reads the project netlist and cataloged switch details. It writes the wiring and load checks to ../simulation/speaker-selector-candidate.json.

CB-458. check_normalled_return_gain.py exports the current Main netlist, inserts its two K2 poles and J3/J4 wiring into each complete return model, and compares a guitar input on both channels. Use the [empty-jack report](../simulation/return-swing-review.html#cb458) and [run data](../simulation/normalled-return-gain.json) to compare SEND loading and the speaker output at each control setting.

check_normalled_bridge_replay.py captures the filter output with the 60 kΩ bridge input load at 85 °C, then plays the mean of the final ten cycles into the receiver. Compare JR1 and speaker errors in the two available coupled controls before using a different case.

CB-462. [Grounded shunt capture](reduce_return_winding_shunt.py) accepts simultaneous white and black waveforms, a same-sine calibration and black probe impedance. [The independent calculation](check_return_winding_shunt.py) drives three loads at seven frequencies and checks the output against the earlier loaded model.

CB-467. Run check_return_winding_offset.py with NumPy, matplotlib and the local ngspice runtime. It reads the saved transformer and load models and writes the idle-current examples, capacitor sweeps and response plot. Check the direct-wiring comparison against the separate two-leg ngspice circuit.

CB-469. Use reduce_return_winding_power_balance.py with the loose transformer power manifest. Run check_return_winding_power_balance.py to test known input/output power and bounds. plot_return_winding_power_balance.py renders the two 1 kHz examples from the receipt.

CB-470. Run check_normalled_return_completion.py with the same three vendor models as CB-458. It regenerates the native Main netlist, verifies the circuit fingerprints, and uses the original full-duration time check and measurement window. Use --cache for completed results and --refined to test a smaller maximum step in the limiting case.

CB-480. Run check_reservoir_screen_drains.py with the pinned TI TL431LI average and Diodes Incorporated US1M models under KiCad Python. Rebuild the plot with plot_reservoir_screen_drains.py using system Python. Check terminal currents, the 385 V DC control and both integration steps.

CB-481. check_parallel_reservoir_start.py accepts the same checksum-verified US1M model as CB-358 and evaluates the two 56 µF, 600 V cans in the staged cold-start circuit. plot_parallel_reservoir_start.py draws the saved case ranges. Compare the original controls with cold-preamp-sequence.json.

CB-482. Regenerate the two CB-482 receipts with check_preamp_start_pass.py and check_preamp_start_stress.py. Each takes the same pinned US1M file as CB-481. Then run check_preamp_cutoff_ramp.py for the isolated capacitor and plot_preamp_start_pass.py for the winding and rail chart. Check that the cutoff port and the sum of all parallel branch currents agree at the same instant.

check_domestic_return_samples.py uses the saved mixer load and bridge solver to compare a center-tapped Mable winding with the full winding and the AL-AT31 catalog limit. It writes simulation/domestic-return-samples.json. Compare the calculated drive with the supplier’s full-level winding test.

For the first loose-winding reading, reduce_return_winding_ratio.py accepts a single loaded trace and a same-signal calibration trace. Supply --unit, --low-terminals and --high-terminals together to record the specimen and both signed pairs. Compare the recorded polarity with the marked winding before using the ratio. The three-load calculation remains available for filter design.

check_mable_return_gain_trim.py reads the saved winding and bridge results for one 1 kHz check. It writes ../simulation/mable-return-gain-trim.json. Check the predicted lower-leg resistance against the fixed resistor and the available trimmer travel.

CB-495. check_mable_filter_trial.py applies the saved Mable half winding to three filter circuits and calibrates each at 1 kHz before comparison. Supply the three vendor model paths as shown in the return-filter study. plot_mable_filter_trial.py draws the spring-active curves from the resulting receipt.

CB-496. Run check_one_stage_filter_bench.py for the standalone filter. Use check_mable_borrowed_bridge.py for the TI board with the external two-resistor divider. Supply the same manufacturer model files named by their command help. Compare the physical scope points with the correct fixture.

CB-499. Run check_heater_array_start.py with the same Diodes Inc. US1M SPICE text as check_preamp_start_pass.py. Run plot_heater_array_start.py to plot the new receipt. Check that both legacy deck hashes match before using the loading comparison.
check_heater_array_rated_output.py repeats the one T04 case that had the least slow-trip margin. Supply the original SiC, US1G, BAV and US1M models, then verify speaker power, distortion and both winding monitors.

CB-504. Run check_mable_rated_speaker.py with the SiC, US1G, BAV199, US1M and TLV9152 model files. It rebuilds the CB-363 clean guitar test and fits the fixed CB-495 return network in the same 198 V circuit. Check the two return signals, the two time steps and the unchanged original control in ../simulation/mable-rated-speaker.json. check_mable_playing_rating.py changes only the guitar source for the separate 25 W check. Compare consecutive 100 ms measurements before using a rated input.

CB-504 figure. Run plot_rated_return_levels.py with standard Python and Matplotlib after saving the matched Mable speaker receipt. The figure compares the finest-step fundamental voltages at the same five nodes.

CB-506. Run check_mable_parallel_rating.py with the same five model files as CB-505. It measures the charged parallel reservoir and the 8 Ω output while the CB-482 regulator feeds the playing preamp. Check both charging pulses, the separate bleed and leakage loads, and the absence of the retired PA340 high-voltage load.

CB-507. Run check_mable_parallel_108.py with the five model files used at 198 V. It installs the same running power supply on the saved 108 V circuit and uses the 60 Hz monitor timing. Check the detector margins and the two time steps in mable-parallel-108-rating.json.

CB-511. Run make_winding_test_tone.py to write the 60-second 1 kHz PCM stimulus to ../simulation/mable-1khz.wav. Check the sample rate, steady period and endpoints on the generated file. Set the actual winding voltage with an AC meter specified for 100 mV at 1 kHz.
