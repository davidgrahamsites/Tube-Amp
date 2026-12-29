# simulation contract

Owner: Renegade integration agent. One job: retain scoped simulation electrical simulation fixtures and results.

## Inputs
Paths in this contract are project-root-relative unless named as local. Read `simulation/requirements.md`, the owning module circuit and the saved local decks/results. Local edit/evidence surfaces include `2026-11-12-task.md`, `HV-198-0-1.12.cir`, `HV-198-0-1.cir`, `HV-198-150-1.12.cir`, `HV-198-150-1.cir`.

## Process
Run evidence, not full hardware qualification. Read model assumptions, logs and convergence limits before using a result. Keep source inputs, stable scripts and run products identifiable by their registered roles. This contract adds navigation in place; it does not rerun, relocate or approve the existing design. New active runs belong in a revision module with separate tools, evidence and products.

## Outputs
The local files listed above and their children remain the module outputs. `brain/catalog/FILES.json` indexes their roles and hashes; `brain/materials/register.json` identifies the owning material route.

For FB-344, use the [signal checks](signal-checks/CONTEXT.md) on the saved records. At the next run, check native timing and time-step convergence before taking a spectrum. For a new linear reverb response, preserve the full wet tail and compare with a separate low-level burst.

## Human check
Open the local output with its source/reference and confirm revision, unresolved limits and actual part or circuit identity before using it for the build. For native CAD, inspect the render and pin/geometry checks; for runs, inspect assumptions and logs.

For tube model selection, read [the solver review](solver-sources.html). The [source ledger](solver-source-links.json) records retrieval and applicability. [Plate-current comparisons](tube-plate-curves.json) come from the pinned archive and [DC fixture](../tools/check_tube_plate_curves.py). Compare one listed voltage tuple against its named chart before using a model for clipping or dissipation.

CB-195. output-stage-review.html and its two-page print edition report the transformer-ratio, mixer-drive and loaded-grid studies. output-load-target.json and grid-recovery.json retain the numerical evidence. Reproduce using ../tools/check_output_load_target.py and ../tools/check_grid_recovery.py. Compare assumptions with the winding and supply chosen for the prototype.

CB-196 and CB-197. Read return-and-mixer-review.html for the dry/wet mixer study and normal pedal-loop comparison. Its sibling PDF is the print edition. Numerical cases are in loaded-return-mix.json, return-mix-transfer.json, mix-equal-power.json and normal-signal-chain.json. Check the 6.6 kΩ output match, both wet phases and the quietly terminated tank before reusing the gains.

CB-198 through CB-201. Read main-supply-review.html for the 372FX rail review, nominal coupled 25 W comparisons, and the 372HX and 372JX winding study. Each section links the run data and assumptions. Compare winding RMS current and distortion at the same speaker power. Treat hardware and cabinet checks as open.

CB-202 adds winding-line-output.json and winding-low-line-distortion.json. Read main-supply-review.html#cb202 for matched-power and matched-distortion comparisons.

CB-203–205. output-bias-review.html owns the operating-point comparisons, JJ chart validation and return-current review. Read the linked run data and the partial split-schematic inventory before revising the circuit or resuming PCB work. The equal-power and strong-drive tests answer different questions.

relay-interface-review.html pairs the current native Power and Control sheet coverage with the relay driver fault studies. Compare the 100 µs and simultaneous fault rows. Use the linked prototype contact check for physical qualification.

spring-pickup-budget.json records four opposite-phase pickup injection tests. The CB-212 section of return-and-mixer-review.html gives the comparison with dry output and identifies the remaining physical tank check.

CB-213 through CB-220. Read return-swing-review.html. The linked JSON files retain the native channel, PA pin span, receiver mute, bleed resistor, overload replay, detector timing, grounded clamp and feed-window runs. Check the stated supply reference and elapsed time before comparing cases.

CB-221 and CB-222. output-bias-review.html links screen-ceiling.json and screen-bias-window.json. Compare low-line speaker power and distortion with high-line idle current, each screen’s dissipation and average cathode current under overload.

CB-223 through CB-233. Use output-bias-review.html for the grid-drive, bias fault, mixer and cathode-current trials. Use main-supply-review.html for the shared and separate heater references. Each section links the numerical receipt. Check whether each result is a full final window, then compare the actual cathode and winding currents, heater terminal voltages, and speaker power at the stated distortion.

CB-234 through CB-241 link the fault and heater supply receipts from the same two reviews. Distinguish current replay from full amplifier transients. Compare winding and capacitor RMS currents, minimum converter input, peak branch voltage and the duration of each valid audio window.

CB-242 through CB-247. main-supply-review.html links the combined 25 W match and precharge trials. output-bias-review.html links the cathode bypass faults and suppressor trial. Inspect recorded minimum and maximum stress separately from the final 100 ms average.

CB-248 through CB-255. Read output-bias-review.html and main-supply-review.html for the shutdown, heater and playing-burst studies. The raw evidence is output-shutdown.json, center-tap-detector.json, sampled-trip.json, latched-drive-mute.json, fast-cathode-trip.json, el34-heater-ballast.json, rectifier-choke.json and playing-bursts.json. Confirm warm-load assumptions and trip behavior against the prototype before selecting parts for layout.

CB-256 through CB-262. winding-trip-cycles.json, mute-contact-transfer.json and choke-rated-power.json cover playing and component comparisons. ht-precharge.json, ht-start-window.json, screen-start-clamp.json and screen-clamp-playing.json cover charging and screen overvoltage. The matching numbered HTML sections state each test boundary.

CB-263 through CB-270. The main supply report links guard-rated-power.json for the new matched 25 W runs. Its CB-264 through CB-270 sections follow a failed timed bypass through warm-load, contact, cutoff and voltage-permission trials. Open each receipt to distinguish a measured simulation waveform from a candidate part rating.

CB-271 through CB-273. start-detector-window.json records detector window and single gain-fault results. main-supply-review.html links the floor projection and FreeCAD results owned by the mechanical module.

The main-supply review is the full HTML report. CB-274 through CB-276 link the winding-current, voltage-agreement and comparator results. Check both bypass decisions for every half-gain case against charge-agreement.json.

CB-279 through CB-283 in main-supply-review.html cover hot coil pickup, turnoff, rapid mains restoration and the independent winding trip. The electrical decay time and the imposed physical contact times are separate quantities.

Main-supply review sections CB-284 through CB-289 link the main-loss, fresh-cycle and backup-pickup evidence. Check the two 20 ms cases with and without the second detector. Its 0.585 ms physical opening reserve depends on assumed coil and contact timing.

Read CB-290 through CB-292 in main-supply-review.html. Compare the two refined primary-make cases and the 160 ms reservoir voltage under single and double welds in primary-disconnect-pair.json.

Read main-supply-review.html through CB-304 for restart proof, loaded low-line dropout, independent screen protection and screen-loop stability. The portable measurements are the per-case JSON files linked in each section. Verify the 198 V, 6 V dropout audio result, the late SCR failure and the weakest intermediate-voltage phase margin. Those three checks use different fixtures.

Read main-supply-review.html through CB-309. Compare the matched 198 V runs in loaded-screen-supply.json and screen-feed-recovery.json. Check the 1.23 mA high plateau and truncated traces in screen-dropout-transition.json. screen-feed-guard.json holds the 500 and 505 V fault sweeps. screen-dump-energy.json holds the separate discharge energies and holding-current replays.

Read main-supply-review.html through CB-317. The winding, cathode, single-contact and dual-contact evidence is in loaded-trip-response.json, loaded-trip-actions.json, receiver-trip-backup.json and return-series-trip.json. inlet-fuse-screen.json separates the normal and welded start pulses in both settings. pa-dump-return.json and screen-resistor-parts.json hold the PA energy return and actual resistor trials. Inspect the 151.28 mA shunt-only case and the two-feed 100 µs firing-delay calculation.

CB-318 screen-feed-tolerance.json contains the eight warm 25 W part-limit tests. The report shows both matched and mismatched feed values at 108 and 198 V.

CB-319 winding-sensor-margin.json contains the actual-clock comparison of the current detector with 15 warm circuits. Check both the 255.52 mA healthy reading and the 276.66 mA lowest reading at or above the winding rating.

CB-320 mains-selector-paths.json records both intended voltage settings and wrong or bridged static paths. See the primary configurations and the remaining hardware checks in main-supply-review.html#cb320.

CB-321 startup-shunt-limits.json holds the shared shunt tolerance, analog thresholds and 216 stage decisions for each sensing scenario. Check normal start availability separately from half-voltage fault rejection.

Read main-supply-review.html from CB-322 for the three optical inputs at JM905, their electrical release and the loaded EL34 fault. Compare return-contact-drive.json, return-driver-release.json and filtered-return-trip.json. A single dry contact fails the loaded 1 kHz criterion with the mixer mute failed. CB-325 mains-selector-part.json checks both intended settings and 42 single-pole faults on a numbered switch.

CB-326 reverb-trip-shunt.json applies the tube trip to the existing K3 wet contact. CB-327 reverb-coil-release.json evaluates its gate drive and delayed closure. The final wet-contact delay and contact bounce need an assembled relay test.

CB-328 through CB-331 record wet-output-heat.json, reverb-flyback.json, damped-reverb-trip.json and reverb-driver-margin.json. The 26 loaded contact-bounce replays pass the 150 mA screen. Compare the worst tube case with the fine-step replay. The original wet-output resistor exceeds its continuous rating under a forced output fault. Measure installed relay timing and cooling on the prototype.

CB-332 stores the 560 Ω R616 evaluation in wet-resistor-part.json, wet-resistor-buffer.json and wet-resistor-trip.json. Read the R616 thermal and audio margins, then compare the worst of 28 loaded replays against the finer time step. The independent 450 V / ±3.2% R618 voltage trial fails; the 267.11 V and 400 V trials pass.

CB-333 through CB-339. Read main-supply-review.html from CB-333 for both mains settings. early-rail-start.json and preamp-local-cut.json contain the preamp and charged-fault replays. mixer-fault-paths.json, mixer-capacitor-fault.json and mixer-working-voltage.json distinguish connector continuity, individual pulses and periodic RMS. preamp-cut-driver.json and control-supply-total.json record the cutoff parts and combined 24 V load. Compare the charge and power bounds with a physical prototype when available.

CB-340 preamp-run-permit.json records the 64 timed startup, brownout and rearm checks. The supervisor assertion-time sensitivity and presence threshold require separate hardware evidence.

CB-341 through CB-343. In main-supply-review.html compare the 198 V fine-step result with the coarse result before judging the 25 W limit. preamp-guard-audio.json and control-supply-inrush.json hold the audio and fuse comparisons. The latter includes only the visible 230 V manufacturer trace. preamp-monitor-feed.json compares current margins, a shorted feed resistor, and powered trip/reset at 300, 320 and 550 V.

CB-344 preserves the separate 24 V supply comparison in preamp-control-fed-audio.json. CB-345 uses the independent raw monitor in preamp-independent-audio.json. CB-347 adds the two nameplate voltages and their high-line limits in preamp-both-mains-audio.json. Compare the same installed resistor pair across all six mains points and inspect the fine 198 V result.

CB-346 records the eight loaded speaker cases in preamp-winding-rated.json and the thirteen overdrive, short-note and rectifier cases in preamp-winding-overload.json. preamp-winding-threshold.json compares winding-current margins with the remaining time for the mains contactor to disconnect.

CB-348 records the passive two-reservoir startup bounds in preamp-restart.json. Compare the preamp rebound when only one node reads zero with the result after four continuous seconds below the specified voltage. The detector input, independent monitor startup and real backfeed paths still need qualification.

CB-349 winding-calibration.json carries the retained shunt, assembled gain and offset targets, calculated current margins and a bound on disconnect time. Compare the original and calibrated 275 mA cases. Physical calibration is pending.

CB-350 preamp-winding-mains.json and protected-mains-output.json compare 25 W and both winding detectors with the 0.100 Ω sensor physically represented in all six simulated mains points. CB-351 preamp-restart-time.json records the four-second startup timing bounds and a separate socketable counter model. Physical low-voltage and monitor-ready inputs remain open.

CB-352 through CB-356. The [main-supply review](main-supply-review.html#cb352) shows the two discharge pickups, monitor-ready wiring, two-mains output test, minimum regulator load and between-sample event capture. Read `preamp-low-sense.json`, `preamp-monitor-ready.json`, `preamp-winding-restart.json`, `protected-restart-mains.json`, `preamp-detector-regulation.json` and `preamp-restart-capture.json`. On the unbuilt prototype, retain hot leakage, actual charge thresholds, cold monitor startup, reset timing and fuse coordination as physical checks. The two incomplete coarse monitor integrations are recorded beside the finer completed runs.

CB-357 through CB-359 results are preamp-mains-clear.json, cold-preamp-sequence.json and inlet-fault-coordination.json. The [HTML review](main-supply-review.html#cb357) gives the assumptions and outcomes. CB-360 records the completed powered matrix in [preamp-monitor-release.json](preamp-monitor-release.json). Inspect its diagnostic replays, completed time, model-valid ranges and finer-step comparison in the [HTML review](main-supply-review.html#cb360). The original replay circuit and solver log are adjacent.

CB-361 records T2, S3, J5 and R31 in [output-tap-interface.json](output-tap-interface.json). Read the [output-stage review](output-stage-review.html#cb361) for China listings, the rejected winding model and the loaded response comparison.

CB-362 compares the two limiting low-line amplifier decks against cold and warmer candidate winding resistance. Read [six matched cases](output-copper-drive.json) and the [loaded output review](output-stage-review.html#cb362). Read both drive-match attempts and tube operating points together.

CB-363 traces the loaded J3 and J4 ports, JR1, V4 and the EL34 grids at 25 W in [rated-loop-levels.json](rated-loop-levels.json). [channel-loop-envelope.json](channel-loop-envelope.json) holds the separate native-input and powered PA340 checks. Check the SHA of the rated deck against CB-362 before using either interface.

CB-364 records the powered idle point in [output-low-line-idle.json](output-low-line-idle.json). [speaker-resonance-small-signal.json](speaker-resonance-small-signal.json) holds the port-level comparison between the resistor and a measured free-air speaker resonance. See the [scope and results](output-stage-review.html#cb364). [speaker-resonance-load.json](speaker-resonance-load.json) retains the finite-drive comparisons and the coarse 94 Hz impedance discrepancy alongside the finer replay.

CB-365 uses [the measured speaker band](speaker-impedance-band.json) and [candidate winding and feedback results](candidate-feedback.json). For each tap, check the manufacturer transfer before applying the project gain-margin, unity-angle and peaking screens. The cabinet driver represents the 8 Ω position.

CB-366 records the adjusted trimmer and matched low-line results in [hot-bias-margin.json](hot-bias-margin.json). Check the completion field before using the three rows.

CB-367 records [feedback-burst-decay.json](feedback-burst-decay.json). Each row holds two time-step trials and an independent terminal loading calculation at five frequencies. Check driven tone, quiet-cycle tone and absolute departure from idle separately.

CB-368 links [hot-rated-protection.json](hot-rated-protection.json) to the exact 8 Ω graph fit and calibrated detector. [hot-rated-protection-nominal-high.json](hot-rated-protection-nominal-high.json) adds the four loaded nominal and high-line inputs. [hot-bias-idle.json](hot-bias-idle.json) records six independent silent-input cases. Check final matched power, both trip margins and completion of every waveform before reusing the operating point.

CB-369 stores the low-line and nominal hot, 1 kHz distortion curves as each simulation completes. Check the two windows at every level before reading the power brackets. Compare the rated J4 and JR1 fundamental levels with the separate overload replay.

CB-370 stores the six hot operating points, feedback screens and 5/10/20 kHz Presence comparisons in [hot-feedback-envelope.json](hot-feedback-envelope.json). [hot-feedback-tolerances.json](hot-feedback-tolerances.json) gives all four component corners at those operating points. Check the reconstructed cold control and both independent feedback probes before using the circuit envelope.

CB-371 stores the common-input, low-line results for the three matched resistors in [powered-output-selector.json](powered-output-selector.json). Compare load voltage and current, fixed-tap voltage and both calibrated margins.

CB-372 stores [pa-feed-negative-budget.json](pa-feed-negative-budget.json). Compare the minimum loaded PA+ at the high resistance endpoint with the allowable negative magnitude from the low resistance fault endpoint. A supply-span result requires both.

CB-373 stores [pa-reserve-window.json](pa-reserve-window.json). Read each input’s rail margins and the independent 0.700 V receiver limit. The zero-span voltage fixture does not predict short energy or device survival.

CB-374 stores [pa-tracking-response.json](pa-tracking-response.json). Compare peak time, final upper-pin excess and the extra DC load from the stronger divider.

CB-375 writes `pa-buffered-tracking.json` after every finished waveform. Check the individual pin limits, 0.700 V receiver condition and record completion. The shorter runs and the 100 ms reserve tests answer different questions.

CB-376 records the input-transfer comparisons in `pa-input-transfer.json` as each waveform finishes. A zero or reversed interval between the actual power pins requires explicit treatment. Check the open-switch capacitance, reference network and unselected device assumptions before using a passing waveform.

CB-377 records the time-resolved lower excursion in `pa-transfer-excursion.json`. Compare both time steps and the actual reference node with the physical PA pins before assigning the fault to a contact or divider.

CB-378 records the transformer load, normal 25 W interface and clipped four-harmonic projection in `transformer-return-window.json`. Read [the winding comparison](return-swing-review.html#cb378). Check published input voltage, actual winding transfer and unrepresented harmonics before a component selection.

CB-382 records the two Mable listings and their available variants in `domestic-return-windings.json`. Check the measured excitation level, copper resistance and actual reverse response before selecting a winding.

CB-383 and CB-384 record the fixed-gain transformer waveform and the power needed to correct it. Read [the circuit replay](return-swing-review.html#cb383) and [ideal correction](return-swing-review.html#cb384). The sampled clip and sinusoidal bounds do not qualify the physical bridge or winding.

CB-385 and CB-386 cover the six loaded effects-return feedback circuits and the Hammond 1608A drive envelope. Read [feedback stability](return-swing-review.html#cb385) and [Hammond excitation and loss](return-swing-review.html#cb386). Inspect the zero-delay encirclement and the two different 1 kHz inductance test conditions before judging an implementation.

CB-387 and CB-388 record [the fixed effects filter](return-swing-review.html#cb387) and [the 15 V driver current limits](return-swing-review.html#cb388). Read the two passing winding assumptions and the 24 V idle-current example before using the values in component selection.

CB-389 records the Eminence free-air load at four bass frequencies against the CB-364 resistor deck. Read the [speaker current and power comparison](../../component-selection/evidence/driver-comparison.html#cb389) with [the numerical receipt](ragin-cajun-bass-load.json).

CB-390 and CB-391 compare the [two-shunt pulse test](return-swing-review.html#cb390) and [winding detector timing](return-swing-review.html#cb391). The [pulse receipt](return-bridge-pulse.json) and [threshold and timing receipt](return-fault-detection.json) contain simulator evidence at zero pedal input.

CB-392 records [the bridge pulse timer screen](return-swing-review.html#cb392) and its [calculation and transient receipts](return-pulse-qualifier.json). Distinguish the timer tolerance from assumed comparator and latch delay.

CB-393 compares the [Carvin transformerless spring send](../../component-selection/evidence/driver-comparison.html#cb393) with 600R-1 using the [shared source and coil receipt](spring-tube-send.json).

CB-394–396. In return-swing-review.html, compare the same-mode BD idle-current interpolation with the complete supply replay and the choke tolerance cases. Trace the rail allowances in return-mode-current.json and the commanded shunt delay in return-choke-timing.json. Check the modeled thermal and receiver margins against the actual loaded parts before acceptance.

CB-397 and CB-398. Read return-swing-review.html from the detector check. The 90.9 kΩ receiver tests, 82.5 kΩ timing projection and idle carrier spectrum have different inputs. Check both actual shunt gates at fault onset before accepting the timing.

CB-399 and CB-400. Read [playing-signal protection](return-swing-review.html#cb399) and [the equalizer trial](return-swing-review.html#cb400). Check the settled receiver level, fault phase, command reference and numerical resolution before using a residual. Follow the links to each factory and run receipt. A calibrated fault stimulus does not certify the gain of the normal circuit.

CB-401. Read [timer startup polarity](return-swing-review.html#cb401). Compare the early rearm counterexample against the falling-edge circuit. Distinguish the powered latch result from the external rail guard and measured gate behavior.

CB-402 and CB-403. Read [the mute supply budget](return-swing-review.html#cb402) and [regulator margin trial](return-swing-review.html#cb403). Use the two separate gate returns and the held control load when comparing prospective sources. The auxiliary supply module owns the simulation inputs and outputs.

CB-404–406. Read [playing fault completion](return-swing-review.html#cb404), [floating supply winding](return-swing-review.html#cb405) and [local gate voltages](return-swing-review.html#cb406). The native receiver model and the free secondary pulse test answer different questions. Check both against the actual isolated supply and gate wiring.

CB-407 to CB-409. The return-swing report reads the control-supply and gate-converter results from `../aux-supply/results/`. Inspect the two failed rearm cases and their revised circuit. Check peak gate bias against both the receiver range and the device rating. A calculation or simulation does not sign off the hardware.

CB-411 and CB-412. Read the return-swing report for the local detector failure and independently fading floating gate supplies. The auxiliary supply directory owns CB-411. The receiver module stores the gate and JR1 observations for CB-412. Distinguish the modeled mute command from an installed fault-report path.

CB-414. Inspect `return-low-bias-audio.json` for the 18.55 V reference, 15.75 V trial and two added drain-to-source conductances. Check the fundamental at both time steps. Qualify real hot leakage and slow-ramp mute timing separately.

CB-415 and CB-416. Use `return-pedal-pwm.json` for the 1.35 V peak pedal-source test, its sampled differential commands and the failed 82 pF control. In `return-jack-transfer.json`, compare the signed jack-transfer peaks with the fixed-contact control, including the open interval and the 4.25 ms after contact.

CB-417. Inspect `return-jack-mute.json` for all three reproduced held-mute conditions and each incomplete release. The jack has no automatic pre-mute command in the present schematic.

CB-418. Compare `return-release-charge.json` and `return-release-charge-refinement.json` with the incomplete CB-417 release. Use `return-release-solver-control.json` to check why the independent simulator’s bias excludes its pulse prediction.

CB-419–421. Read the [bridge mute](return-swing-review.html#cb419), [contact order](return-swing-review.html#cb420) and [pedal settling](return-swing-review.html#cb421) checks. Their machine-readable records are `return-bridge-mute.json`, `return-contact-order.json` and `return-pedal-settling.json`. Compare full time windows and the stated numerical controls before using the result.

CB-422. Inspect `return-delayed-bridge.json` for the quiet waiting interval and post-restart extrema. Read `return-delayed-bridge-marker.json` for the original incomplete time-marker runs. Compare 8 Ω load voltage with the short-delay control in CB-419.

CB-423 to CB-426. Read the [sustained-pedal comparison](return-swing-review.html#cb423), [winding impedance](return-swing-review.html#cb425) and [loose-jack timing study](return-swing-review.html#cb426). Their calculations are `return-playing-restart.json`, `return-winding-loss.json` and `jack-contact-fixture.json`. Use the [driver price comparison](../../component-selection/evidence/driver-comparison.html#cb424) for prototype quantities.

CB-427. Read the [full-level insertion and removal comparison](return-swing-review.html#cb427) with [voltages and convergence](return-live-jack.json). Use [the sustained-note overlay](return-playing-restart.svg) to compare commanded restore with uninterrupted playback.

CB-429. Read [the 20 kHz loading comparison](return-swing-review.html#cb429) and [six switching runs](return-ready-capacitance.json).

CB-430. The [effects-return timing review](return-swing-review.html#cb430) uses the auxiliary-supply module’s [false-edge cases](../aux-supply/results/return-false-echo.json). Actual detection, accepted clock pulses during brownout and gate closure need the [prototype timing check](../../../docs/engineering-reader/prototype-checks.html#ready-loss).

CB-431. The [isolated monitor and clock comparison](return-swing-review.html#cb431) reuses the two-island receiver at 20 kHz. Repeat both maximum timesteps when comparing capacitor loading. High-frequency noise from an installed isolated converter is a separate measurement.

CB-436 records common EL34 grid-bias loss in output-bias-loss.json. Read output-bias-review.html#cb436 and output-bias-loss.svg. Compare the contact-opening time with the 100 ms plate-power trace on the same run. The ideal voltage trip is a trial. The factory and solver settings live in ../tools/check_output_bias_loss.py.

CB-437 saves grid-bias-hold.json for the generic reservoir and grid-bias-hold-component-faults.json for a BAV199 trial. Read the black circuit drawing, matched shutdown graph and part limits in output-bias-review.html#cb437. Check both sides of the charging diode when tracing detector coverage.

grid-bias-hold-branch.json records low/high 220 V service under five faults with 100 kΩ in the capacitor branch. grid-bias-hold-rated.json uses the same trial branch at all six mains settings and the T04 matched-output test. Check both source hashes and calibrated trip margins when considering a design change.

CB-438. Open output-bias-review.html#cb438. Compare the open-element and 10 µF shunt traces in bias-reserve-proof.json. The estimator corners and conditional RC times are in bias-reserve-limits.json, the interlock states in bias-reserve-start.json and the loaded 25 W cases in bias-reserve-rated.json. Confirm physical isolation and sensor calibration separately.

CB-439. Read the [independent bias review](output-bias-review.html#cb439). independent-bias-transfer.json records the initial source, independent-bias-isolation.json records the paired circuit and continuous post-handoff voltage checks, and independent-bias-residual.json records warm decay and bank midpoint behavior. Compare the one-junction waveform with the paired transfer table before using its timing.

CB-440. Read the [warm-restart voltage review](output-bias-review.html#cb440). residual-monitor.json records signed error, lookup faults and power budgets. residual-monitor-start.json records the combined interlock. residual-monitor-decay.json and its SVG preserve the bank-and-midpoint discharge example. residual-monitor-rated.json records six loaded audio conditions. Verify the two illustrated contact paths terminate independently at their measured node.

CB-441. Read the [filter tolerance review](return-swing-review.html#cb441). return-filter-parts.json nominates the high and low component combinations at each tone. return-filter-fitted.json records the directly driven receiver, repeated maximum steps and the nominal control. return-filter-adjustment.json records common and independent coefficient tests after trimming. Compare the 20 kHz requirement against the points on return-filter-parts.svg.

CB-442. return-filter-redesign.json records the four individually trimmed builds and all twelve direct frequency responses. Inspect the upper limit in [the precision-filter comparison](return-swing-review.html#cb442). return-winding-test-loads.json provides complex gain, mixer load and uncertainty for the [loose-winding test](../../../docs/engineering-reader/prototype-checks.html#loaded-effects-winding).

CB-443. Read return-upper-band.json for the electrical meaning of the 16 kHz check. return-gain-distribution.json records the required high-voltage drive and the direct downstream dry/wet and clip comparisons. The physical transformer tests and final driver choice are open.

return-precision-playback.json confirms the strong 20 kHz levels for the two limiting precision builds. return-upper-band.json locates the separate small-signal crossing.

The 16 kHz musical comparison uses two identified Gibson SG direct recordings and one matched cabinet-microphone recording from EG-IPT. guitar-16khz-recordings.json gives the source, detection limits and per-partial levels. Read the [spectrum and receiver comparison](return-swing-review.html#electric-guitar-upper-band).

CB-444 and CB-445. Read [CB-444](return-swing-review.html#cb444) for the PA340 supply test and [CB-445](return-swing-review.html#cb445) for the transformer comparison. The [blank winding worksheet](return-winding-measurement-template.csv) takes real voltage ratio and phase readings. Keep those readings separate from the model results.

CB-446. [Compare the guitar-band gain and the separate overload test](return-swing-review.html#return-musical-band-decision). The [precision-filter results](return-passband.json) and [drawing](return-passband.svg) show signed gain differences against the original return.

## CB-448 guitar recordings and speaker power

Start with the [instrument and pickup report](instrument-pickup-power.html) and its [recording and power figure](instrument-pickup-power.svg). The [guitar recording survey](instrument-di-survey.json) identifies each direct file, pitch annotation, analysis window and band level. The [bass sources and recording results](bass-pickup-sources.json) cover optional bass use. The [16 kHz recording check](guitar-16khz-recordings.json) and [20 kHz recording check](guitar-20khz-recordings.json) supply the earlier upper-band evidence.

The [amplifier power receipt](instrument-power-transfer.json) contains 30 labeled frequencies on three matched resistors, a separate 575-point sweep per tap, and eight pickup-and-cable combinations at 30 frequencies. Select the tap and voltage reference before reading watts. Compare the 15 kHz result at constant measured J1 voltage with the result at constant pickup-source voltage. Use the [calculator and analysis instructions](../tools/CONTEXT.md#cb-448-guitar-recordings-and-speaker-power) to reproduce the comparison. The installed combo still requires speaker, distortion and full-power checks.

## CB-447 spring switch and dry-level results

[Small-signal results](fixed-return-reverb-states.json) cover both settled spring relay positions. [Playing-level results](return-spring-level.json) record the drive and mixer voltages. Read the run conditions and limits in the [return report](return-swing-review.html#cb447).

## CB-449 direct effects-return supply sequence

The [shutdown receipt](return-rail-sequence.json) contains fault timings, currents, stored charge, input-pin margins and the playing controls. The [supply-voltage graph](return-rail-sequence.svg) shows the two passive alternatives. Read the [engineering decision](return-swing-review.html#cb449) before using a sub-minimum-voltage prediction.

The [loose-winding current fixture](return-winding-current-fixture.svg) shows the shunt polarity, winding terminals and external test load for the [input-current and loss measurement](../../../docs/engineering-reader/prototype-checks.html#winding-current). Actual unit traces and recorded probe values provide the physical evidence.

CB-452. return-rail-loss-retry.json identifies the original fault, three completed time-step refinements and two independent control replays. Review return-swing-review.html#cb452 for the PA340 model operating limit and actual hardware check. Reproduce with ../tools/check_return_rail_loss_retry.py.

CB-454. return-winding-ratio-checks.json records the known inputs, two-channel calibration and corrected values for 21 synthetic captures, with the downstream winding worksheet exercised at all seven frequencies. It contains no physical winding readings. Reproduce it with ../tools/reduce_return_winding_ratio_checks.py.

CB-455. The [return level adjustment](return-swing-review.html#cb455) identifies R909 on the pedal buffer. Compare the published gain limits with the [1 kHz calculations and loaded runs](return-bridge-gain-trim.json). The [circuit drawing](return-bridge-gain-trim.svg) shows the proposed trimmer connections. A fitted unit still needs both input levels and the winding current checked.

CB-456. [Speaker-selector wiring and load checks](output-stage-review.html#cb456) compare five native schematic paths with the SCHURTER lug numbers. speaker-selector-candidate.json records the check and its limits. Check the loose switch before attaching its leads.

CB-458. The [empty effects return](return-swing-review.html#cb458) compares the original PA340 and two calibrated bridge drivers. In [the run data](normalled-return-gain.json), compare the SEND terminal, the normally closed J4 tip, JR1 and the 8 Ω speaker load on each channel. The [wiring drawing](normalled-return-gain.svg) identifies both K2 poles.

The [bridge replay](normalled-bridge-replay.json) checks the one missing coupled case against two completed controls. The [numerical limits](normalled-return-solver-limits.json) retain incomplete trials. Keep the 32-cycle periodic replay separate from the 96 ms coupled result.

CB-462. [Load, source and shunt results](return-winding-shunt-checks.json) give 21 synthetic checks. Compare the [return-shunt connections](return-winding-grounded-shunt.svg) with the actual loose fixture before taking readings. [Bench instructions](../../../docs/engineering-reader/prototype-checks.html#cb462).

CB-467. [Effects-return driver offset](return-swing-review.html#cb467) explains the [winding current examples and capacitor trials](return-winding-offset.json). Read the [response curves](return-winding-offset.svg) against a direct wire at the same load. Only actual signed terminal voltage and winding resistance can establish steady current on the prototype.

CB-469. Copy the [power worksheet](return-winding-power-template.csv) for measurements of a single loose transformer. The [known-answer checks](return-winding-power-checks.json) and [plotted intervals](return-winding-power-bounds.svg) use a linear synthetic model. Check the [connections and uncertainty](../../../docs/engineering-reader/prototype-checks.html#cb469) before attaching probes.

CB-470. The [full 96 ms run](return-swing-review.html#cb470) closes the remaining no-pedal case. normalled-return-completion.json adds the missing case to the original CB-458 matrix, records separate repeated controls and identifies the electrical network and numerical settings used. The CB-458 receipt preserves the 17 original results.

CB-480. [Screen paths during plate-bank discharge](reservoir-screen-drains.html) links the numerical cases and drawing. Compare the actual feed terminals, lower capacitor zero and circuit-ground voltage on the same trace. Hardware remains open.

CB-480 and CB-481. reservoir-screen-drains.html shows why the series bank can reverse a capacitor with the regulator and guard connected. parallel-reservoir-start.html compares the full-voltage parallel bank at cold start. Read each matching JSON for conditions. The matched 132 V [centre-tap replay](parallel-bank-ct.json) identifies the fast trip after preamp connection in the simplified regulator. Check each actual capacitor current, can temperature and charge after a single wire opens.

CB-482. [Preamp cutoff closure](preamp-start-pass.html#cb482) records the 14 cold starts, the six branch-current checks and the unchanged winding trip setting. Compare the pass-stage input, switch branch and parallel-capacitor current at the same sample. A real startup capture remains open.

mable-return-gain-trim.json records one active 1 kHz Mable half-winding calculation. Check the modeled JR1 lower limit against the highest obtainable voltage with the existing fixed resistor. Bench-try the suggested trim only after measuring the sample.

CB-495. Read return-swing-review.html#cb495 for the nominal Mable filter choice. The schematic and gain plot accompany mable-filter-trial.json. Check the actual half winding first. Then adjust the one-stage bench trim at 1 kHz and compare guitar-band gain against the reference.

CB-496. Read return-swing-review.html#cb496. Use one-stage-filter-bench.json for the three scope readings. Use mable-borrowed-bridge.json for the loaded 1 kHz model. Record actual filter and winding readings against their stated stimulus and load.

CB-499. heater-array-start.json and heater-array-start.svg give the two coupled starts with the intact CB-498 preamp heater divider. Compare against the matching 14 s starts in preamp-start-pass.json. Follow the new circuit and limits in ../../component-selection/heater-divider-rating/resistor-array.html#startup-load.
The matching warm 108 V case is in heater-array-rated-output.json. It retains the original-drive miss and the adjusted-drive result. The small slow-current margin needs a physical check.

CB-504. [Clean guitar through the Mable return](mable-rated-speaker.json) follows one 1 kHz signal from the usual guitar input to the 8 Ω speaker load with 198 V, 50 Hz mains. Compare JR1, mixer voltage and speaker power against the matched original return. Check the time-step spread and slow supply settling before using the absolute output.
The [25 W guitar-input check](mable-playing-rating.json) keeps the same trim and changes only the pickup test amplitude. Compare its 100 ms speaker readings, two time steps and calibrated mains-winding readings.

CB-506. mable-parallel-rated-speaker.json holds the 198 V playing check with two full-rail capacitors, the two-device preamp pass circuit and the calibrated Mable return. Compare the final two time steps, calibrated winding readings, net ripple and nominal per-capacitor current. Check both actual capacitor currents and temperatures on the prototype.

CB-507. Read [the two rated low-mains results](mable-rated-speaker.html#cb507). The [supply drawing](parallel-bank-supply-path.svg) identifies which transformer feeds each load. Compare the 60 Hz detector settings and late 100 ms blocks in [the 108 V run](mable-parallel-108-rating.json) with the 198 V playing test.

CB-511. mable-1khz.wav supplies the first home test on a disconnected Mable transformer. The 60-second file plays a fixed digital level. Measure the actual analog voltage at 8–0. [Home hookup and reading sheet](../../component-selection/current-build/1608a-bench-parts.html#mable-readings).
