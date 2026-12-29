# Supply and protection calculations

Owner: Supply design. Check startup, shutdown and restart without operating equipment.

## Inputs
Read the protected baseline, the CB-481 charge sequence, the HD-007 two-device trial, the local ATL431 model and the manufacturer US1M model.

## Process
Use the same rail names throughout. Capture first violations and failed controls. Keep charge, operating current and interruption as separate quantities.

## Outputs
Keep source code here and results under [evidence](../evidence/CONTEXT.md). Do not write private model files here.

## Human check
Check that both terminals of C29 and C30 see the full rail. Check that the bleeder midpoint is absent from the bank sensor.

## Heater paths
Run heater_midpoint.py for two low-voltage midpoints and one high-voltage divider. Run heater_path.py "$T" 18 22 24 27 30 36 40 45 50, then run it again with only "$T" to compare all 192 results. Keep the 48 CB-241 controls separate. Run heater_feed.py "$T" for the warm DC loss comparison and heater_inrush.py "$T" for the bypass trial. Verify the cold-tube law separately. See [heater.html](../heater.html).

## Restart check
Run restart.py with the current load assumptions first. Then run pickup_check.py, restart_limits.py, consent.py through sequence_check.py and passive_tail.py. Use Python with NumPy. Keep the hardware latch, pickup integrity and contact motion as separate checks. See [restart.html](../restart.html). Repeat the 45 delay tests after any timing change.

## Choke and bank checks
Use the verified US1M model for [weld.py](weld.py). Keep it outside the repository. Run [guard_pulse.py](guard_pulse.py) and [guard_motion.py](guard_motion.py) with the same scratch directory. Compare native peak current and integrated energy. Rebuild [ripple_split.py](ripple_split.py) after the playing and integrated records change. Follow [charge.html](../charge.html). Check the single-open and single-short cases independently.

## Preamp supply
Follow [preamp.html](../preamp.html). Rebuild the first 28 cases with replay_start.py. Use preamp_switch.py and ramped.py for supply control. Keep cutoff.py exclusive to the off-state audio shunts. Compare the 13 delayed-reference trials in reference_close.py. For the C28 fault use falling_rails.py, fall_pulse.py, reversal_tail.py, cut_trip.py, cut_step.py and cut_detail.py. Compare the initial rail before reading a falling peak. Retain rejected trajectories. Stop at the first absolute limit. Check current direction on each path.

### Preamp heater source

Use [heater-source.html](../heater-source.html) to read the 5 V doubler calculations. Run heater_feed.py and the original cold and window checks before the STPST10H100SF trial. Use trench_heater.py, trench_limits.py, heater_band.py, heater_turns.py and trench_start.py on the same transformer inputs. Match the suffix, current sign, copper temperature and input power. Verify the 0.97 turns control fails at 198 V for voltage and 108 V for winding current. Check cold start, precharge proof, ripple, leakage and both sides of each fuse on hardware before acceptance.

## Protection decisions

Read the [bias evidence](../bias.html) and [discharge results](../closeout.html#supply). Keep the earlier quiet and near-limit charge cases separate. Check the late R40 time and the screen rebound after a forced opening. Verify supply assumptions and installed thermal duty before approving a part. No interrupted sweep qualifies the circuit.

Use `screen_limits.py`, `screen_drain.py` with the saved US1M model directory, then `guard_power.py`. See [the screen trip](../screen.html) and [the local supply comparison](../evidence/guard-power.json). Confirm 100 µs exceeds the broader fault limit. Check the latched cases and the forced-open cases separately. The 40.010 ms source interval is a model assumption.

Run `guard_faults.py` after the initial gate reserve comparison. Check the [two-diode cases](../screen.html#separation). `guard_rating.py` changes only the fallback load and its two readouts in the warm rating model. Confirm the other 76.95 kΩ path remains in place and both inner junctions of each muted-device model remain past cutoff during playback.

Use speaker_reference.py before reading loaded_guard.py. Compare energy against the analytic tone, harmonic and changing-current cases. Check the stored-energy difference. Ignore the reference resistor voltage approximation for a speaker.

## Read the physical bias contacts

Use `bias_identity.py` after the seven warm deck preparations. Compare the source deck, physical contact table and harness slots with [the bias reader](../bias.html#hold). Reject a main-source assignment to pin 2. Check R440 at the protected bus and record its installed interval separately.

## Read the guarded output rating

Read [the seven resistor cases](../envelope.html). Keep the seven original `playing-` and `combined-offC-` references. Run `guard_rating.py` with the warm deck folder and line settings. Use `rating_source.py` with the same folder. Confirm all sixteen input hashes. Use `ripple_split.py` and `steady_limits.py` to refresh both calculations. Check the errors for both 242 V pairs and the missing 198 V fine control. The table shows only the last pair. Keep speaker and overload trials separate.

## Verify the local discharge paths

Use [the two-string circuit](../bleed.html). Keep the older single chain only as the ideal 440 kΩ model. Run `bleed_cells.py`, `bleed_tails.py`, `bleed_bound.py` and `bleed_verify.py "$T"` in order after the monitor, warm cases and register are available. Use the warm deck folder for the last check. Confirm a 600 V open gap and 221.92 V maximum on an intact resistor with one short. Check the bound without credit for sensor discharge. The detector cannot authorize service.

## Check both socket returns

Read [the EL34 checks](../socket.html). Run `grid_paths.py "$T"` and `grid_dc.py "$T"` with the seven warm decks. Run `grid_probe.py` after both. Check the model and resistance identifiers against the socket and harness records. Confirm 19 interruptions, 240 stationary solutions, 40 direct solver comparisons and 2,592 probe cases. Use the simultaneous rail history for any timing claim. Keep the exact tubes and contact evidence open.

## Locate grid current in the fault model

Read [the EL34 fault](../grid-fault.html). Keep the common-source cases as controls. From the warm deck folder run `socket_loss.py "$T" 10:A:35 10:both:35 12:A:35 12:both:35 10:bus:35 12:bus:35` and `socket_corner.py "$T" 12:A:low:35 12:A:low:17.5 12:both:low:35 12:bus:low:35`. Keep the source trip time consistent on its own run. Verify the stored-voltage history, current residuals, actual supplies and moving mean. The 25 W comparison is a separate check from the cathode trip.

## Compare the driver at two levels

Keep [the 8 Ω model target](../envelope.html) distinct from [real speaker power](../driver.html). Run `python3 -B load_decision.py --check` here with NumPy. Check 14 points, 56 windows and the 220 V control. Use `zero_level.py` and `zero_charge.py` only with the identified model. `speaker_limits.py` must read the reduced filename and verify its content before crediting the low-line records. Never use the 8 Ω result field on a reactive load. Retain the four stopped records. Compare measured power with the signed method.

## Separate grid allocations

Read [the quiet study](../grid-limits.html). Use `pin_review.py <workdir> --check` with the same warm circuit inputs. Verify 63 quiet records and 21 matched three-fault cases. Load each pin explicitly. Treat the shared 20 µA allowance, the 2 + 2 + 16 µA study and the earlier source threshold as separate comparisons. Keep all physical decisions open.

## Rebuild the warm inputs and compare the shutdown paths

Use [the input recipe](../envelope.html#rebuild). Run `rebuild_warm.py --check` with the project Python environment and the private local model cache. Check 14 rebuilt inputs, 63 grid records and 14 speaker records. Read [the common window](../actions.html#fixed). Run `action_review.py workdir --check` with those inputs. Compare 23 runs, 15 pairs, 15 altered examples and eight completed control extensions. `socket_actions.py` adds the preamp and primary actions. `socket_dump.py` measures the branch. `screen_ramp.py` compares one alternate transition. Keep the failed extensions out of all late decisions.

## Compare the release timing and the overload response

Use [the source study](../protection.html). Run each reader with the warm input folder and `--check`. Use `pin_balance.py` for 15 lighter or asymmetric grid loads. Use `source_observer.py` for 10 change trials and 56 saved spans. Use `joint_review.py` for 24 screen comparisons. Use `long_window.py` for six extended primary and preamp controls. Use `line_review.py` for eight healthy line changes. Check that three failed voltage products remain excluded.

Read [the filter level](../filter.html#rating) and [overload comparison](../surge.html). `filter_level.py workdir --check` preserves R909 with two generator levels. `pulse_limits.py --check workdir` checks 14 original transients, 12 socket records and 5,184 repeated detector histories. Keep the full error budget. Do not use repeated samples for actual winding temperature. No power or production decision follows.

## Assess contact timing

Start with [the primary delay study](../contact.html). Run `contact_review.py workdir --check` for 24 primary changes and 8 short discharge comparisons. Run `phase_lag.py workdir --check` for 12 additional 30 ms phase changes. Keep the delay to first motion separate from the 10 µs model opening edge. Use `tail_review.py workdir --check` for 11 solver diagnoses. Exclude two failed initial conditions and all nine incomplete tails from release decisions.

Use energy_sample.py to repeat the four 17.5 µs delayed contact endpoints with storage probes. Begin passive_store.py at the recorded voltages and choke current. Keep that separate circuit out of the interrupted full runs. Use energy_review.py and tail_review.py to check the saved energy and solver records. Read [stored energy](../storage.html). Verify the 132 V C28 hand calculation and the missing stores before comparing part limits.

Use double_burst.py for two 100 ms overloads on a single circuit. Use double_review.py for the 64 step comparison. Check the second continuous peak against its own copied block before deciding if a crossing is credible. Keep elapsed samples separate from clock time. Use [the paired comparison](../surge.html#double). From revision B, run `python3 -B power/warm_checks.py --check` with the project Python and private models to verify the 14 fresh circuits and 14 stored studies without changing the evidence.

Use opening_state.py to check the second detector peak. Compare the first possible update with the recorded peak time. Reproduce the 220 V common shift interval in [the history calculation](../surge.html#history). Never use a made-up initial range for hardware.

## Preserve the second overload and recovery

Use `opening_state.py workdir --check 128` and `double_steps.py workdir --check` for [the finer records](../surge.html#resolution). The one-event records use 128 steps for the 242 V socket case. The paired circuit study includes both resolutions on all three lines. Verify the 220 V result at 830.84375 ms, after drive recovery. Do not infer an operating duty. Run `warm_checks.py --check` to check all 15 studies from regenerated inputs.

## Resolve the tap current

Run winding_capture.py on an isolated simulation folder. Use winding_math.py and winding_monitor.py to separate the physical copper paths from the sampled current. Check the two overloads and recovery in winding_energy.py. Compare the drift limits in winding_precision.py. Keep the original trips in force.

## Check between winding samples

Use winding_extrema.py on the private capture after winding_energy.py. Run it without arguments for the triangle and constant controls. Confirm that the one-cycle and one-second results equal or exceed the saved knot peaks. Keep the ADC timing results separate.

## Bound the shunt opening reserve

Run shunt_window.py, then repeat with --check. It reads the existing spacing archive. Inspect the upper opening state for 132 V at 4 s. Use shunt_direct.py with the private samples and 220:512 242:128 to check each 400 ms record. Repeat with --check. Verify that a lower gain can clear the slow threshold but still leave the opening condition blocked. The forward model does not change the saved ADC file reader.

## Project the two load events

Run shunt_window.py for the archived starts. Compare shunt_direct.py with winding_energy.py on the same captured circuit. Run ../winding-study/display.py after a new precision result. Inspect the recovery crossing at 220 V. A verified reader does not authorize an event.

## Compare restart archives

Use phase_replay.py from shunt_phase.py to compare the new winding current and saved peaks. Run shunt_phase.py with the circuit cache and line:period:steps. Repeat with --check. For a separate processor comparison, run processor_gap.py with the same arguments on the other interpreter. Keep outputs in the processor folder of the cache. Check the closest peaks in [the timing study](../winding-heat.html#timing). Preserve differences and the original limits.

## Test both winding openings

Use shunt_gap.py with the original circuit cache and the line voltage, start spacing in ms and step count. Run shunt_phase.py before opening_room.py. Repeat with --check. Keep the time sequence continuous. Compare the independent weighted squared-current calculation with the original state reader at each equality value. Retain a negative equality result. Keep the archive and current-waveform residuals separate. Use the [existing winding limits](../winding-heat.html#timing).

## Repeated indications

Run opening_room.py on each checked shunt_phase.py capture. Run opening_train.py with the same cache and arguments. Repeat both with --check. The train calculation retains the indication and eligibility masks in the first block. Check the one-second history and the fast window at the seam. Keep opening at 264 mA, slow at 275 mA and fast at 450 mA. Do not treat a repeated recording as another circuit solution.
