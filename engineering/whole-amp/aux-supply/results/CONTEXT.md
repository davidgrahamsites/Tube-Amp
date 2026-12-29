# Auxiliary supply evidence
Owner: Renegade integration. Inputs: native CLI exports and guarded correction receipts.
Process: retain one baseline and one final export for this engineering checkpoint; no release CAD copies.
Outputs: checks, XML, ERC and changed-sheet PDF; source artifacts remain in their owning modules.
Human check: compare electrical correction and unchanged topology separately from schematic readability and full supply qualification.

The envelope subfolder owns the current raw-supply matrix and conditional thermal/preload results. It is separate from the historical C212 native exports; neither evidence set certifies the full supply.

CB-169. u4-foldback.json records the forced-enabled U4 output-short tests and slow-fuse input floors. Check the simulated startup load law before using a recovery result.

CB-171. u4-board-load-cutoff.json holds the 24 startup runs, 12 paired isolated faults, six repeated pulse trains and Claude sensor-failure results. Compare runs at the same source voltage and load law.

CB-178. u4-pulse-memory.json contains sixteen shared-timer and twenty separately timed LTspice cases. Compare the same observation window at both raw voltages. Inspect latch state, regulator enable, bus voltage and terminal energy together.

CB-179. u4-independent-shutdown.json records fault response for each shutdown wire, both wires, storage capacitor faults and downstream startup controls.

CB-179 restart follow-up. u4-restart.json covers eight programmed raw-rail dips. Use the pre-fault and post-trip readings to distinguish a successful restart from a circuit that never ran.

relay-bus-discharge.json records the shared discharge study. relay-output-shunt.json records the individual shunts and the short/open tests. Inspect LED current and integrated charge separately from contact conduction.

shunt-regulator-control.json records the isolated TI regulator cross-check. Eight room-temperature cases returned measurements. The eight hot cases timed out.

CB-236 records three matched controls and six hypothetical heater converter loads in preamp-heater-budget.json. The simulator retains the existing charging, optical and audio loads.

Read start-contact-load.json for the eight U4 load/control runs and dedicated-coil-feed.json for the separate supply budget. Check thermal pickup separately from available watts. The complete human-readable evidence is in ../../simulation/main-supply-review.html.

relay-pickup.json records the load, heat and wiring allowances for four RS-15-12 settings. Compare the 85 °C pickup margin with the full HTML main-supply review.

CB-291 primary-coil-budget.json records the coil and mirror load assumptions. Compare the 0.87 W reserve against additional real interface load before approving a change.

CB-312 aux-primary-surge.json records the VPT30-3330 bank-charging current referred to the inlet. Compare the 90° peak and 60° integral before using it in the mains fuse comparison. Core and control-supply current are additional loads.

CB-395. return-mode-feed.json contains the two historical controls and the 72 native supply conditions at 60.231 mA, two limiting cases at 73.565 mA, and a second integration method at the primary limiting points. Compare the 7.2 Ω feed headroom and each regulator’s junction temperature with the source limits in check_return_driver_feed.py. The 0.20 W loss increment is a sensitivity assumption.

CB-402 and CB-403. Compare `return-protection-feed.json` with `return-protection-margin.json`. The second receipt tests both gate source power endpoints with unchanged bridge and held logic loads. Check both regulator input minima and all four junction temperatures. Verify converter input power, rail sequencing and the installed sink separately.

CB-405. `return-gate-bias.json` compares two magnetics and stores independent SPICE pulse results. Use the source document conditions when comparing off-state JFET leakage. Verify whole-converter input power and load-removal peaks on the sample.

CB-407 to CB-409. `return-held-rail.json` keeps both pull-up trials, timing assumptions and the four nominal part checks plus the release-edge check. `return-hold-charger.json` compares three charger loads with the earlier raw-rail budget. `return-flyback.json` records load removal and restoration on one modeled floating supply. Use the actual rail order and limits in the HTML report before treating a result as evidence for the receiver.

CB-410. Compare `return-flyback-rohm.json` with CB-409. Inspect the 30 V, 70 °C refinement, the reverse voltage on the 150 V part and the peak at removal of the 2.5 mA load.

CB-411. Inspect `return-local-loss.json` for the old pass-open failure, the low regulated endpoint that prevents release, and the final 40 paired-step cases. Compare the minimum detector voltage, the 16 additional supply corners and the remaining physical limits.

CB-413. Read `return-island-threshold.json` for the 32 detector corners. Verify both the arming margin and the operating conditions attached to the published detect delay.

CB-428. Use [return-ready-link.json](return-ready-link.json) for the two signal paths, shunt-supply corners and retriggerable timer. Read [the circuit and fault assumptions](../../simulation/return-swing-review.html#cb428) before choosing the parts.

CB-430. The [fault-injection timing cases](return-false-echo.json) and [comparison graph](return-false-echo.svg) use the CB-413 rail decline and the CB-428 timer corners. They record logic requests, with physical switch timing pending.

CB-431. The [isolated monitor comparison](return-analog-monitor.json) records DC transfer, two central loads, their control and the 20 kHz replays. The [supply graph](return-analog-monitor.svg) and [clock alternative](return-retimed-echo.json) support the [design review](../../simulation/return-swing-review.html#cb431).

CB-432. [Clock power and backed control](return-clock-power.json) records the U5 trial and the held-supply interruption cases. [Raw timing feed](return-raw-clock.json) records the alternate route. Read [the U4 graph](return-clock-power.svg) against the 13 V line.

CB-433. The [timing veto record](return-timing-veto.json) includes input levels, both cross-current directions, shared-permission crossings and fresh-arm checks. Read the [delay graph](return-timing-veto.svg) against the time left after late clock pulses.

CB-434. The [fault comparisons](return-wire-response.json) and [delay graph](return-wire-response.svg) cover a break at a logic input and before the detector divider. The [supply cases](return-wire-feed.json) record the fresh playing runs and the source of the retained empty-input cases.

CB-439. prebias-source-load.json holds both 72-case feed comparisons, four timestep/method checks and six control-supply budgets. Compare both the raw rail and the U4 input at each failed load.

CB-477. `return-series-echo.json` holds the event results and limits. `return-series-echo.svg` shows the proposed fixture wiring. Check each TRIG, the final pulse count and both gate closures on the loose fixture.

CB-484. return-gate-brownout.json contains matched bias-decay cases and separate output failures. return-gate-brownout.svg plots the gate decay and permission times. Physical measurements are pending.

CB-486. return-dual-gate-sense.json contains the coupled comparator cases, open-wire calculations, clock-event cross-check and power budget. The gate wiring and permission-time figures accompany the engineering report. Hardware data are pending.

CB-504. return-mute-witness.json contains modeled DC currents from a source-verified single branch. return-mute-measurement-template.csv contains empty measurement fields for both physical branches. Record matched capture IDs, actual reserve, timing and uncertainties. Keep the blank template separate from populated hardware records.

CB-512. central-timer-adapter.svg shows the front of the purchased bare carriers. central-timer-wiring.csv is the wire list for one clock and the two central timers. Compare with the pinned manufacturer board using ../tools/check_central_timer_wiring.py. No measured timing is included.
