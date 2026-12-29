# Relay and control checks

Owner: Low-voltage control design. Separate logic, winding and contact limits.

## Inputs
Use the [switching contract](../../control-switching/contract.json), previous timing, independent power-loss and mute tests. Use both documented clamp branches.

## Process
Read the frozen inputs. Check each conducting path and stored energy. Test permission, reset, clocks and control rail failures separately. Do not operate a relay.

## Outputs
Place the calculation programs here and write their numeric evidence under [evidence](../evidence/CONTEXT.md).

## Human check
Trace both sides of JR6.4 and JR6.5. Reconcile switch state, local diode, harness current, remote diode and contact state.

Run pedal.py then selector.py with Python and NumPy. Check the [pedal assumptions](../spring.html#control). Keep the standard cable and the optional 8.2 kΩ adapter separate.

Run enable.py with the scratch folder containing the original serialized TI model TLV4041R1.lib. Run phase.py after enable.py. The [timing report](../phase.html) distinguishes the raw timer comparison from the sampled return. Run mute.py with the vendor source folder. The [capture checker](../mute.html) uses mute-record.js for calculations only. Run auxiliary.py with a scratch path to check both banks. Run protected_load.py with the same path for the additional 2 mA load. Use feeds.py to check the selected resistive drop, heat and fault cases.

Run commands.py to replay the archived switch timing and 18,432 contact sequences. Run k3_transients.py before k3_high.py. Run reset.py for U3. Use the [relay and reset report](../control.html). The high-input comparison supersedes only the 16 V suppressor choice on the development circuit.

## Regulator and permit checks

Run pin_capacitance.py with the saved public Samsung family page as the first argument. Read the DC bias table, preserve the input hash and compare two and three capacitors. Keep C204 within the modeled charge interval. Check actual capacitance and equivalent series resistance at both regulators. Run relay_permit.py after the PowerControl package check. Compare the U301 and U302 pins, function table, input levels and single-open time. Confirm at the actual receiver. See [the power checks](../power.html).

Use dump.py with the same local diode source folder as damped.py. Vary C221, Q201 switch resistance and R234 over 128 cases. Save dump.json. Check the independent sustained-fault estimates through ../kit/verify.py. Keep real interruption time open.

## Separate J4 supply

Run `jack_power.py` after the signal timing calculation. Run `jack_supply.py` for the second series regulator, LED drive and shutdown states. Check [the 0.30 V comparison](../jack-power.html#stop) during a supply fall. A logic-low result alone cannot establish the absolute pin limit. Use `pickup_budget.py` and `jack_budget.py` with a dedicated scratch folder for the combined raw and regulated loads. Keep each observed current under its own heading.

## Logic load and U4 shutdown

Run pickup_budget.py with a scratch folder and 0.120 for the 464 cases with the restart draw. Keep old as a Boolean in the raw records. Retain the earlier circuit digest as prior_deck. Use logic_budget.py and logic_margin.py with that folder and the verified B340LA source. Compare both voltage and current in [the 5 V decision](../logic.html#budget). Check a high loaded tap and a low remote tap. An endpoint can still contain capacitor current.

Use u4_start.py, u4_fault.py, u4_compare.py, u4_resolution.py, u4_validation.py, u4_inhibit.py and u4_review.py in that order. Use the approved LT3086 model and source hashes. Pass the scratch folder to the simulation programs and the two trace checks. The fault and review checks take no argument. Confirm C223 on U211 and C241 at U4 input. Read the [physical and numerical limits](../u4.html) together. Run u4_command_bounds.py separately. The lost-wire model in u4_command.py disconnects the A actuator. Do not grant automatic restart. No hardware command is part of this calculation.

Run u4_command_bounds.py and u4_command.py with its scratch folder for the direct-wire comparison. Run receiver_window.py, enable_trials.py and pilot_limits.py for the local receiver and its proposed pilot. Repeat the two wire breaks on a cold start and read Q, SHDN, the detector supply and the actual bus independently. A source of clock edges can defeat the hold. Keep the 12 V enable separate from the primary quiet interval.

## Keep the start request separate

Use [the receiver study](../receiver.html) after the direct command. Run `u4_receiver.py` and `pilot_replay.py` with a scratch folder. Rebuild the 54 deck comparisons with `receiver_review.py`. Use `first_edge.py` for the separate state check. Verify the 190 ms rejection and 10 µs miss. Keep the false first edge open. Keep the raw monitor current separate from the 5 V control budget.

## Match the currents to the supply model

Read [the complete supply study](../aux.html). Start from the 464 cases in supply-10mA.json. Use bank_options.py, bank_screen.py, pickup_budget.py and jack_budget.py with scratch folders. Supply 0.120 as the second argument to pickup_budget.py. Keep raw J4, raw restart sensing and the U5 service load separate. Run aux_currents.py to match every final deck at the bank terminals. Run aux_limits.py, aux_parts.py and control_24.py for the conditional limits. Run aux_verify.py after signal/bridge_budget.py. Check row 102 by hand. Verify the old ST part fails all 48 low records and the earlier sinks exceed the junction target in 24 records. Keep all four regulator approvals open.

## Check a shorted K3 clamp

Use k3_series.py, k3_forward.py, k3_survivor.py and k3_trace.py for the temporary series pair. Compare [the electrical release time](../k3-pair.html). Record mechanical motion separately. B1 keeps D343.
