# Auxiliary supply qualification
Owner: Renegade integration. One job: qualify the control and reverb low-voltage supply and its local support parts.
Inputs: ../reverb-600/circuit.json and native sheet08, component selection and manufacturer regulator guidance.
Process: bounded repairs preserve functional interfaces. tools/correct_c212.py owns the guarded C212 value correction; results retains native before/after evidence. Read review.md before using any result.
Outputs/public seam: review.md and results/c212-checks.json for the historical correction; envelope-contract.json, envelope-review.md and results/envelope for the current raw-supply/conditional-thermal screen. Exact socket/heatsink implementation remains in component-selection/socketing and the populated chassis.
Human check: verify actual local capacitor placement, socket/contact fit, regulator heat and startup behavior. A datasheet value correction does not qualify the whole supply.

Current R215 change and acceptance limits: preload-review.md and preload-contract.json. Results/preload contains native before/after reports, exact-family package excerpt, guarded integration receipt and updated raw-load simulations. This supersedes the historical unadopted-preload proposal only.

Current load/model seam: load-review.md, load-contract.json and results/loads. This supersedes the room-temperature relay load in the prior raw screens, retaining R215. calculate_loads.py binds the existing control cold-coil assumptions to actual relay and heater references; screen_cold_loads.py adds current-path RMS/peak evidence; check_loads.py audits the result. It does not qualify complete loads, trace sizes or purchased parts.

Unadopted transformer options: transformer-review.md and transformer-candidates.json own the115/230V candidate comparison in120/220V operating modes. Results/transformer-candidates retains the current comparison. The review links a ready-to-review supplier inquiry; no message or order has been sent.

Advance-mute hold-up seam: hold-up-contract.json and hold-up-review.md own the unadopted adjustable-regulator/raw-reservoir comparison. results/hold-up distinguishes the rejected 25 VA tolerance corner from a targeted 50 VA reference. It does not modify transformer selection, native CAD or the complete current budget. Actual detector/contact timing, China sourcing and populated fit remain open.

November25 VAL-064: current load contract and results/loads include native R619/R620. [Integration review](../reverb-600/rail-load-integration/review.md) owns the updated72-case current/heat table and32-case candidate brownout regression. The hold-up factory consumes this extra load for future runs; existing results/hold-up and transformer comparisons remain historical snapshots.

November25 VAL-069: envelope-contract.json working audio allocation is70mA per rail, with native rail loads still added separately. Current results/loads are refreshed; load-review.md links the source-bound passive budget in ../pcb-measured-r/current-budget/. Earlier envelope/transformer/hold-up products remain historical until explicitly regenerated and reviewed.

CB-008. Supply qualification owns guard_transformer.py and guard_regulators.py under tools. Run them in this order with KiCad Python. Both read existing load and transformer contracts and produce results/guard-*.json. Check winding RMS, raw extrema, available regulator heat paths and charging surge against actual hot hardware.

CB-009. Supply qualification owns the dedicated regulator sink trial. Run tools/regulator_cooling.py against the CB-008 load profiles. Compare results/regulator-cooling.json with temperatures at the regulator tabs, sink and inlet in the closed cabinet.

CB-010/011 compares U4 cooling and accounts for the added cutoff control load. Read the [return supply and heat report](../effects-loop/common-buffer/gain-cutoff-template.html).

CB-022. Compare both floating-charger feed currents with the preceding raw-fed relay design. Check the capacitor, regulator inputs and half-winding in the same loaded state. [Power trials](../effects-loop/common-buffer/shunt-device.html#cb022).

CB-029 uses the [charger and transformer report](../effects-loop/common-buffer/shunt-device.html#cb029) to compare the secondary current limit against both raw rails.

CB-036. Read the [cold-reservoir trials](../effects-loop/common-buffer/charger-protection.html#cb036) before allocating space or selecting the transformer.

CB-039. [Review the four-can cold supply and the remaining 4.4 mV](../effects-loop/common-buffer/charger-protection.html#cb039).

CB-044–045. See the [real rectifier trial](../effects-loop/common-buffer/charger-protection.html#cb044) and the [U4/U5 resistor loads](../effects-loop/common-buffer/charger-protection.html#cb045). Verify the loaded voltages and heat on an assembled supply.

CB-050. The [separate U5 sink calculation](../effects-loop/common-buffer/charger-protection.html#cb050) gives U4 more margin. Measure case and air temperature at both sinks.

CB-096/097. The raw-voltage interlock uses 8 mA of additional 5 V budget in the [monitored auxiliary supply trial](../effects-loop/common-buffer/charger-protection.html#cb096). The candidate U4 feed is 7.5 Ω and the U5 feed remains 20 Ω.

CB-108. Read the [installed cooling targets and mounting limits](../effects-loop/common-buffer/charger-protection.html#cb108) before reserving the regulator sink space. Check the four simultaneous mounting loads with the cover in place.

CB-134. Run tools/main_audio_load.py with KiCad Python for the additional Main audio load, present and separate-U5 sink trials. Outputs and all assumptions are in results/main-audio-load.json and ../three-board-layout/layout.html#cb134. Check installed thermal transfer with the prototype cover in place.

CB-135. Run tools/internal_sink_options.py to compare installed sink targets with the CB-134 per-case losses. See ../three-board-layout/layout.html#cb135. Verify heat transfer on the assembled tray.

CB-137. Run tools/bridge_trace_drop.py after exporting native rectifier copper. The 36 source cases per feeder condition check rail voltage. Bank attachment points remain provisional. See ../three-board-layout/layout.html#cb137.

CB-138. Run tools/loaded_bridge_feed.py to replay the current trace network and separate winding-end, centre-tap and reservoir feeder trials. Compare finished conductor and contact resistances with the tested cases. See ../three-board-layout/layout.html#cb138.

CB-139–140. Run tools/reservoir_delivery.py for the split charging and delivery conductors. Run tools/reservoir_transformer.py, tools/bank_winding_margin.py and tools/bank_start_surge.py for the 100 VA option. See ../three-board-layout/layout.html#cb139 for part and measurement conditions.

CB-141–142. trench_bridge_feed.py checks the prospective dual-anode diode and 8.6 Ω feed. bank_copper_network.py extracts the five-tab network from the current KiCad board. routed_bank_feed.py applies the extraction to the loaded model. See the corresponding JSON receipts in results and layout.html#cb142 in the three-board module. bank_heat_limit.py checks the nearly lossless current path that sets the highest U4 temperature.

CB-143. winding_connector_feed.py tests the removable JST winding connection and the RS02B feed pair. See results/winding-connector-geometry.json for the scratch-board geometry and results/winding-connector-feed.json for the four loaded cases.

CB-144. The new dual-anode PCB is the input to the foil network, loaded feed and phase/thermal checks. See ../three-board-layout/layout.html#cb144. Previous CB-142 extraction takes the historical CB-139 board, available at Git revision 5262cd0.

CB-145. The repacked-bank receipts resolve all seven trial connector pins. The feed-terminal-fault receipt covers a short between the feed and U4. See ../three-board-layout/layout.html#cb145.

CB-146. The protected-bank and protected-input-short receipts screen one local electronic fuse and the 8.6 Ω supply feed. See ../three-board-layout/layout.html#cb146. The native board still uses the earlier feed.

CB-147. Fused-bank outputs cover both delivery fuses and both charging fuses. The two 3.9 Ω feed resistors, slew control and direct U4 mounting are circuit trials. The active keyed board has the same seven supply polygons used in CB-145.

CB-148. The two TPS26630 switches are a circuit trial on a replaceable service carrier. Inspect normal headroom, single-failure startup and surviving-switch stress before attempting its footprint.

CB-178. Compare common and separate timing channels for U4 using the loaded board before applying the output short. Inspect the actual regulator enable and bus in addition to the two detector outputs.

CB-179. Keep the supervisor that controls the upstream fuse powered ahead of that fuse. Inspect the pre-fault bus as well as the final bus when evaluating a simulated interruption.

CB-183 tests the U5 discharge diode, regulator and D206 short faults. See [40 native runs](results/u5-discharge.json) and [the design decision](../three-board-layout/layout.html#cb183).
