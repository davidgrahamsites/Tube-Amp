# One-stage return, spring and signal checks

Owner: Audio design. Test the revision B calculations and circuit models.

## Inputs
Use the CB-495 electrical model with the three original semiconductor files and the [design review](../../design-review/index.html#return).

## Process
Check the deck digest before changing the circuit. Separate fitted part values, acceptance limits, model assumptions and adverse tests. Keep the original outputs intact.

## Outputs
Place calculations here. Write numeric results under [evidence](../evidence/CONTEXT.md).

## Human check
Check the fitted R909 series resistance and trimmer separately. Compare the 1 kHz level with the connected receiver. Repeat with the actual winding before release.

Run tank.py and seed.py with the same external scratch folder as return_model.py. Use seed.py to check five prior settled voltages. It calls wet.py with a verified cell solution. Inspect the [spring report](../spring.html).

Run panel_faults.py before graded.py and panel_tail.py. Run panel_ac.py for the clean-channel response. Pass the scratch directory from power/warm_net.py to wire.py and budget.py. Compare the two calibration circuits in [the panel report](../panel.html). Check each control setting against its own baseline. Keep gain and phase tests independent.

## Drive controls
Use `drive_feed.py` to construct the two DC blocks. Run `drive_survey.py` after the warm references. Check the 10 Ω warm stimulus against `drive_edge.py`. Run `cold_gain.py` with the waveform folder from `power/control_rails.py`. Recheck the time grid and rail hashes. Do not apply R17 and C12 twice. Compare `drive_response.py` with `drive_spread.py` for independent tolerance. Check the pulse at the grid and the loaded gain at both buffer ports. Keep guard options separate until their large-signal checks pass.

## Speaker and input reference

Use the [feedback bounds](../feedback.html) and [speaker comparison](../speaker.html). Read the cable current and the current through the driver separately. Use the same source, feedback tap and controls for each load. Recheck the drive voltage at J1. Keep the matched resistor as the power reference. Check measured impedance and phase before accepting either fit.

## J1 comparison

Read [the joined solution](../instrument.html). Follow j1_source.py, j1_power.py, j1_compare.py and j1_sampling.py in order. The current is inside the speaker cable shunt. Check the 84 Hz measurement against the exact load. Review J4 and fixed-trim limits in [the decisions](../closeout.html#return). Keep the incomplete drift and insertion studies open.

Use `loose_fixture.py` for the 1 kHz model of the signal generator, transformer and two probe inputs. Read the winding from `../../simulation/mable-filter-trial.json`. Compare the [result](../evidence/loose-fixture.json) with the independent calculation from 1 V on the high side. `loose_record.js` evaluates a plain record without DOM or storage access. Verify a touching pair of resistance intervals selects no end.

Select loose C0G trial parts with `trim_bins.js`. Keep the 820 pF reference and the 1,500 pF comparison separate. Check that the worst sum error stays inside ±3.675 pF at 1,470 pF. `jack_drive.py` bounds the proposed MUTE input separately from the fast receiver clocks.

For T05, compare [fixed trim](../filter.html) and [J4 timing](../settling.html). `trim_decision.py` consumes the five fixed-trim studies, six resolution pairs and centered comparison. `jack_decision.py` consumes the original, delayed, preset, extended, loaded and interlocked J4 runs and driver check. Both write derived decisions in evidence. Confirm 0 of 10 adverse ordinary cases and 9 of 10 tight cases at 20 kHz. Keep the held pulse distinct from the 0.379 V modeled release pulse.

## Return winding and wiper checks

Run dcr_jobs.py with a private model folder in a fresh process. It completes the loose AC tests before the installed simulator can retain its shunt option. Use wiper_range.py for the adjustment range and winding_bins.py for the separate capacitor selections. Keep the two raw resistance readings and the later lead-corrected trial distinct. Hold hardware changes until the winding and the installed gain are known.

## Measure the return power in the model

Use trim-centered.json with bridge_draw.py and a scratch folder. Integrate the two bridge outputs with bridge_energy.py. Check the 15 V filter meter independently. Run bridge_budget.py after control/aux_limits.py. Read [the return load decision](../aux.html#bridge). Check that the 20 kHz upper case fails with the second channel on or with another 200 mW of loss. Keep the actual carrier current open.

Use `loose_wave.js` to calculate RMS from one normalized capture. Keep time in seconds and channel voltages in volts. Use CH1 for input. Subtract simultaneous CH2 samples before RMS on the loaded pair. Verify 0.79 V RMS in opposite polarity gives 1.58 V RMS and that identical signals give zero. No automatic measurement or acceptance.

## Keep the winding models distinct

Use [the equal gain comparison](../winding-gain.html). Run `loose_options.py --check` in a fresh process. Use `loose_match.py workdir --check` with the private models for the full return. Do the loose AC calculations first. Run `loose_limits.py --check` for the stored results. Run `loose_solver.py --check` only as a separate process. It deliberately loads the 10 fF shunt to test option retention. Check both margins for each level. The low drift direction can exceed the high voltage limit. Keep the 78 earlier decisions intact. Compare peak values at both step limits before making a filter decision.

## Link the choke and rail trials

Run winding_bins.py for screen, fine and audio. Use bin_snapshot.py to recover the cold, drifted and transient settings. Use carrier_jobs.py for the two-leg meter. Keep carrier_meter.py independent of the supply budget. Rebuild the first reference with carrier_record.py and then the first misses with choke_check.py. Repeat both with --check. Read [the return load and opposite misses](../filter-loss.html). Verify the direction of each miss against the limits and the cycle 17 power split before interpreting a fit. A resistance substitution after calibration is only a sensitivity check.

## Audio and held gain

Run carrier_matrix.py with the circuit cache and --check --decks. Inspect the [108 cases](../filter-loss.html#all-legs). For the [6.5 µH selections](../choke-fit.html#audio), run fixed_specimen.py with the circuit cache and 20000:1000 20000:20 20:20000 1000:20000 20:1000 1000:20. Repeat with --check. Use the first frequency to select the specimen. Check the second frequency with the same gain and drift. Keep the owner's loose winding results separate.

## Rebuild the earlier resistance work

Use dcr_jobs.py with the local circuit cache for the [earlier T05 comparison](../winding-data.html). Run --ac-only in a fresh process for the 18 linear controls. Do not edit the old instrument record. Run dcr_read.py with --cache and the cache path. Repeat it with --check. Compare the 36 matched pairs and both winding losses. Use dcr_settle.py with the cache and 166-1-0 164-1-0 166-0-60 for the separate duration trial. Compare the cycle 18 fundamental with the original and the subsequent values. Keep the waveform change and the fundamental change separate.

## Fixed assembly reader

Use fixed_specimen.py to generate the remaining tones for each existing circuit. Use fixed_review.py with the cache path and --check after saving the result. Run fixed_reader.py and repeat with --check. Verify [the three-tone calculator](../fixed-audio.html) with fixed_reader.cjs at 1,210 and 390 pixels. Keep the 1,944 current comparisons distinct from the 162 voltage checks.
