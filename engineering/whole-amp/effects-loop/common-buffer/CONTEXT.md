# Common-buffer headroom decision
Owner: amplifier integration. One job: distinguish normal output-power requirements from overload preservation before selecting the approved common loop buffer.

Inputs: DEC-016, current reverb-600 circuit at f3d258d, effects-loop loaded_feedback_model and generic tube models. Process: compare an unlimited common buffer with explicit 10/12 V output ceilings, using the same preamp, spring-send and output interfaces. Outputs: contract.json, review.md, source-bound decks and measured comparisons under results. No native mutation or device selection. Human check: verify actual transformer/load and listening/bench overload behavior before accepting a reduced voltage envelope.

Done-condition for this pass: completed or explicitly failed bounded comparisons, numerical refinement for the deciding case, reproducible metrics and a justified next architecture action. An ideal clipping model cannot qualify an op amp, pedal protection, noise, rail sequencing or physical safety. Estimated effort: one finite headroom comparison. Existing blocks and all six build requirements remain intact.

CB-002 task: qualify the discrete composite recovery direction before adopting a tube-interface connector or route. Inputs: composite-return.json, archived TI OPAx134 model and declared Microchip-informed generic MOS sensitivities. Owner: integration. Process: standalone DC, closed-loop AC, return-ratio and bounded transient comparisons; preserve active native files. Outputs: composite-review.html and results/composite-summary.json. Done for this pass: reproduce compensation failure/correction and identify current/thermal/model limits. Actual devices, sink, protection, integrated loading and physical validation remain separate gates.

CB-003: operating-point.json selects five CB-002 cases; tools/operating_point.py derives released internal guesses from the valid nominal point, compares original/guided closed/loop fixtures and saves results/op-*. tools/audit_operating_point.py checks raw currents, square-law equations, complex AC crossings and hashes. Done-condition: reproduce invalid points and validate recovered DC/AC without changing CB-002 or native CAD. Human check: never treat initialization as physical startup; keep real devices, full-swing heat/current and integrated loading open.

CB-004: output-heat.json owns the ideal load and thermal assumptions. tools/output_heat.py writes results/output-heat.json. Done-condition: verify load-current and steady heat arithmetic before device selection. Human check: qualify actual integrated capacitance, continuous hot safe operating area, insulated mount and populated heat/screw clearance; a thermal budget alone approves none of these.

CB-005. Integration owns the loaded return-port trial. Join the nominal CB-002 servo and the 600R-1 downstream model through the coupling capacitor. Use the prior open-port probe to check load admittance. Run tools/integrated_load.py with KiCad Python, then tools/audit_integrated_load.py. Read results/integrated-load.json and the CB-005 section of composite-review.html. Done for this trial when all nine cases have a traceable result and each small-signal load agrees with the independent probe. Human check: measure capacitance from the recovery output through its installed harness and verify the selected stage on the bench. Effort: one bounded simulation and load audit.

CB-006. Integration owns the protected return-stage trial after CB-005. Use the hashed Apex Berkeley models, TI macro and CB-005 downstream fixture. Run the three factories listed in apex-return.html. Read signal, stability, fault and thermal results from results/apex-*.json. Human check: verify the supply and independent trip, midpoint startup, external jack isolation, carrier heat path and case temperature before any native layout. This pass delivers a simulation candidate and a placement decision.

CB-007. Amplifier integration owns the 310 V supply and mute trial. Read supply-cutoff.html for the circuit, parts, limits and hold decision. Run its listed factories and tools/audit_supply.py. Inputs are the guarded CB-006 return, existing auxiliary cases and manufacturer limits. Outputs are results/supply-*.json. Human check: establish raw maximum, trip time, signed-rail warning, residual port step and installed package temperatures before three-board placement.

CB-008. Integration owns the receiver guard. Use the CB-007 circuit, PA340 model and the coil, switch and gate data in sudden-loss.html. Run the guard factories in tools with KiCad Python. Compare the fast-fault, detector, gate injection, handover, loaded audio and sustained-load receipts. Human check: capture simultaneous rail, gate and mixer waveforms and compare the populated audio load before placement.

CB-009. Integration owns the winding and revised rail trial. Use winding-rail-fit.html, tools/low_line_rail.py and tools/rail_winding_audio.py. Results are in results/low-line-rail.json and results/rail-winding-audio.json. Compare port, winding, regulator and cutoff waveforms at the same load and temperature before placement.

The CB-010/011 audio, cutoff and cabinet checkpoint is in [the engineering reader](gain-cutoff-template.html).

Integration owns the CB-012/013 [shunt device checks](shunt-device.html). Compare the opposed-device charge and switching results with the 0.50 dB gain, 1 V residual and 0.70 V injection limits. Measure the two installed devices, driver and harness before placement.

CB-014/015 reduce the local capacitors, check actual sensitivity and compare six signal levels with a fixed-capacitance control. Use the same [device report](shunt-device.html). The human check is a simultaneous source, PA output and receiver capture across signal amplitude and a separate mute transient.

CB-016/017 test receiver filtering and charge left after a tone burst. Compare the absolute event peak, voltage before the command and residual 100 ns after it. Human check: capture the same three quantities on the isolated low-voltage receiver fixture. Read the [filter and burst results](shunt-device.html#cb016).

CB-018 puts one SiC switch inside a biased four-diode bridge. Compare the same module using an intact and a shorted floating source. The human check is a simultaneous capture of bridge bias, mixer voltage and bridge current under loss of the charger. [Bridge evidence](shunt-device.html#cb018).

CB-019 measures the floating bridge terminal and the bulk capacitor after loss of the charger. Use the finite-bank fault results and the 2.0 V control tests. The installed human check is a differential pulse capture directly at the bridge and across one remaining bulk capacitor. [Floating bridge reserve](shunt-device.html#cb019).

CB-020 gives each shunt its own bias and closes a short across a charged bank. Check the mixer pulse and local short current separately. [Two-bridge short test](shunt-device.html#cb020).

CB-021–023. Use the manufacturer rectifier model and both charger capacitances. Compare the local short and a mute command after a note; measure the surviving bias at the device throughout handover. [Components](shunt-device.html#cb021) · [Auxiliary power](shunt-device.html#cb022) · [Charger trial](shunt-device.html#cb023).

CB-024–026. Compare the bridge bleed and capacitor damping under audio, post-note and loaded fault conditions. Record hot raw-input current and minimum surviving voltage through the optical handover. [Selected resistance and capacitance](shunt-device.html#cb025) · [Hot charger and finite reserve](shunt-device.html#cb026).

CB-027–029. Test charged reserve margin, enable thresholds and secondary current limiting. [Electrical measurements and supply limits](shunt-device.html#cb028).

CB-030–031. [Raised READY threshold](shunt-device.html#cb030) and [empty-bank charging](shunt-device.html#cb031) cover passive drift, both signed crest faults, stored-voltage timing and the remaining charger path.

CB-032–038. Integration owns the charger output, local READY voltage and mixer fault handover. Compare both regulator pin currents at loss and the mixer voltage after 100 ns. [Charger protection](charger-protection.html#cb034) and [isolated READY interface](charger-protection.html#cb038).

CB-039–041. Use [charger coupling and isolated READY](charger-protection.html#cb040) for the RECOM candidate and its fault trip.

CB-043–046. Read the winding-damper, rectifier, cooling and terminal-capacitor trials in [the charger report](charger-protection.html#cb043) before changing the board interfaces.

CB-047–050. Carry the [560 / 150 / 82 pF filter, 680 pF mixer capacitor and 39.100 kΩ feedback trial](charger-protection.html#cb049) into the combined tolerance and reserve checks. Verify the two-sink thermal assumption in the cabinet.

CB-051 onward. The receiver owns its drive-resistor range, audio response, mute residual and PA heat budget. Use the [drive-resistance comparisons](charger-protection.html#cb053) before selecting output parts. Compare both ends of the output filter under a short.

CB-064–077. Use the [38.200 kΩ gain and full-level checks](charger-protection.html#cb070) and the [reserve-bank damping comparison](charger-protection.html#cb074). Record the actual quiet and playing peaks, resistor temperature and closed-cover clearance before layout.

CB-083–092. This module owns the PA precharge resistor, its bypass observation and the raw window permit. The main path requires a healthy raw window. PLAY also requires a valid PA rail and a proven open-then-closed bypass sequence. Check loss of control power, operating temperature and fitted protection timing before layout. See the [precharge and monitor checks](charger-protection.html#cb083).

CB-098–105. The candidate fixed feed is two 470 Ω HSA50470RF parts. The raw sensor uses two 3.3 nF capacitors and four separate local lower-arm returns. Verify raw lead pickup, PA voltage and feed current at the actual trip and retain the [scope record](charger-protection.html#cb105).

CB-446. The numbers in `contract.json` preserve the original circuit comparison. For the current electric build, keep the 5, 10 and 20 kHz readings. Use the speaker band to judge tone. A difference above 0.50 dB at 20 kHz alone does not reject a return driver. Check the loaded winding and fault protection before selecting the circuit. [Current build decision](../../simulation/return-swing-review.html#return-musical-band-decision).
