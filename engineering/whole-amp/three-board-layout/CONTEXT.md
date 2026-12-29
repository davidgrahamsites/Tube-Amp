# Three-board placement

Owner: Renegade prototype integration.

Inputs: FB-195, the CB-122 circuit checks, ../pcb-measured-r/boards, the separate Reverb connector candidate and chassis.json.

Process: Use tools/place.py with KiCad Python and an empty destination to start a candidate. After editing the saved boards, use the checks under tools/. Edit chassis.json for placement of boards on the metal tray.

Outputs: boards/ contains editable native candidates. layout.html explains the design. review/ holds derived evidence.

Restart · FB-343: Keep placement and routing paused during the whole-amp review. When work resumes, load [tube-amp-design-skill](../../circuit-workflow/tube-amp-design-skill/SKILL.md). Apply [Current loops and noise pickup](../../circuit-workflow/tube-amp-design-skill/references/pcb-current-loops.md) at the [three-board placement check](layout.html#fb342).

FB-344. At the [three-board restart](layout.html#fb344), also follow the [transformer checks](../../circuit-workflow/tube-amp-design-skill/references/transformer-coupling.md). Check the fixed feedback tap, active winding, load and polarity.

Human check: Compare the marked current paths with the selected schematic and harness before routing. Open each board in KiCad. Inspect component-to-connector paths and actual package, housing, heat and tool envelopes. Carry the Fischer check to the final geometry. The owner keeps the already printed sheets during layout.

CB-125 uses the recovered internal port and the two GMSTBVA connector bodies. Look in the layout report for native and supplemental spacing results.

CB-126 applies the 4 mm dry surface rule to the editable board. See layout.html#cb126 for the remaining wet-fault and assembly checks.

CB-127 defines the upright board transform in chassis.json. Tray mounting positions are trial coordinates. The soldered terminal, mated connector and service envelopes require a populated assembly check.

CB-128. Open boards/Renegade_Main.kicad_sch for the editable Main circuit. Inventory, jack simulations and PCB evidence are linked in layout.html#cb128.

CB-130. chassis.json owns the trial Main outline and support reserves. The copper links and full-range hot pedal overload sweep are reported at layout.html#cb130.

CB-131. panel-jack-harness.json owns the effects-panel wire terminations. The Main schematic owns the contact functions. check_main_capture.py compares both endpoints of each wire with the native netlist.

CB-132 screens raw channel wiring in temporary KiCad copies with tools/check_send_spacing.py. Run tools/check_selector_dc.py to compare C6-short stress and small-signal transfer at K2. See layout.html#cb132. The CB-131 board remains the editing baseline.

CB-133 and CB-134. The buffered selector remains a simulation trial. U7 local copper and the 22 µF C214 are on Power and Control. See layout.html#cb134 for the heat trial and the remaining physical checks.

CB-135. Run tools/check_u5_sink.py for the two alternative sink envelopes. Check the resulting locations against real leads, bodies and clip access on the prototype. See layout.html#cb135.

CB-136. power-sheets owns the editable U7 circuit. See layout.html#cb136 and its 11-pin comparison receipt.

CB-137. The four DPAK rectifiers and two winding inputs are locally routed. Run the layout and capture checks, then tools/export_bridge_copper.py and tools/check_reservoir_space.py. See layout.html#cb137 for the physical and electrical limits.

CB-138. Power and Control now specifies 70 µm copper. The bridge and U4 resistor-pair copper are read by tools/export_bridge_copper.py. The CB-137 rectifier-copper.json retains the earlier geometry. Check the current wiring and load screens in layout.html#cb138.

CB-139–140. The two-can bank, transformer and turn-on choices are in layout.html#cb139 and layout.html#cb140. Screen the removable connector geometry and the full heat and voltage envelope before release.

CB-142. The CB-139 native board owns the five reservoir tabs. check_bank_interface.py checks nets and distances. review/bank-reservoir-space.json holds the revised can-fit search. Keep the CB-137 reservoir-space and CB-138 copper receipts as historical evidence. See layout.html#cb142 for the loaded replay with the present copper. check_bank_receptacle.py compares the maximum insulated connector dimensions with all five tab locations.

CB-143. The two-position winding plug uses a scratch-board placement. Its conductor coordinates and remaining native findings are recorded in ../aux-supply/results/winding-connector-geometry.json. See layout.html#cb143 before adopting any part of the trial.

CB-144. Both leads of each STPST10H100SB-TR now connect on the active board. See tools/anode_links.py, review/placement-checks.json and the trench-prefixed receipts. Keep earlier copper receipts for the earlier boards. The revised feed and bank wiring remain proposed.

CB-145. The two keyed bank connectors and their copper are a separate native trial in review/. The active three boards retain the four-diode CB-144 layout. Physical checks follow prototype assembly.

CB-147. JC021 and JC022 are on the active Power and Control board. Use the keyed supply schematics and current placement receipt. The exact Phoenix header and plug drawings select orientation A. Check actual wire and tool access in the assembly. Main needs a pre-relay dual channel stage and transfer mute.

CB-150 adopts the CB-133 circuit on Main. Renegade_Main holds the two-channel buffered selector with U900 before both K2 poles. tools/main_selector.py owns its parts, pin moves, K2 map, guards and open connections. chassis.json owns the right support reserve at (114, 116.35). The six K2 signal nets and the R43 raw end have no copper. 49 schematic parts await placement. Run the layout, capture, pedal-loop and tray checks after each edit.

CB-183 connects C207, R215 and the two negative-bias filter branches. See [layout and fault checks](layout.html#cb183).

CB-185 verifies the six bias nets and the three-pad local return. The [native comparison](review/bias-network.json) records the routes and deliberate trace cuts.

CB-186 checks a smaller feedback capacitor, its gain network and four recovered Main placements. See [the compact trial](review/compact-main/CONTEXT.md) and [the electrical and layout results](layout.html#cb186).

The active Power and Control hierarchy includes the output-grid bias supply. See [CB-187](layout.html#cb187) and the matched [board pin report](review/output-grid-bias.json).

The [four-layer option](layout.html#ground-layer-option) compares the three active two-layer boards with a proposed internal ground stack. Use the saved connectivity counts, layout rules and GB1 contract. Check the charging-current and input-return paths before proposing a board change.

CB-451. layout.html#cb451 compares two and four layers, checks the two pedal header lands against the shop limits, and identifies the remaining physical checks. review/ground-layer-feasibility.json holds the DRC counts by net and the native plated-pad check.

[CB-457](layout.html#cb457) checks the proposed pedal header pad against outer copper and identifies the finished-hole and board-thickness limits.
