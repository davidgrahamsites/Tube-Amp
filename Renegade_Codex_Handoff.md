# Renegade amplifier — Codex handoff

CB-192 · The two optical relay cells are drawn. Power and Control now captures 81 of 129 parts and 197 pins. Four relay interface ERC findings remain. [Readable schematics](engineering/whole-amp/three-board-layout/layout.html#cb192).

CB-191 · Power and Control has 55 open connections, down from 70. Both relay LED current regulators now have local input and current-setting copper. [Driver layout and checks](engineering/whole-amp/three-board-layout/layout.html#cb191).

CB-190 · Two published curve sources expose EL34 strong-drive underpredictions of 54.37 mA and 45.24 mA at different biases. [Solver review and 40-point comparison](engineering/whole-amp/simulation/solver-sources.html).

CB-189 · A tracking clamp keeps the PA340 inputs within the modeled positive-rail fault limit. A simultaneous rail loss, a rail-to-rail short and the mute timing still constrain the design. [PA tracking and fault results](engineering/whole-amp/three-board-layout/layout.html#cb189).

CB-188 · All 171 captured Power and Control pins now have the exact board net names. KiCad reports zero pad net conflicts, down from 69. [Control net names](engineering/whole-amp/three-board-layout/layout.html#cb188).

CB-187 · The Power and Control schematic now covers 69 of 129 parts. All 19 pins of the output-tube bias circuit match the board. The board retains 70 open connections. [Bias schematic](engineering/whole-amp/three-board-layout/layout.html#cb187).

CB-186 · The compact Main trial fits four more original parts and the new DC feedback resistor. Seven parts still need space. The 71.5 kΩ gain network passes all twelve hot audio cases. Sudden PA rail loss still exceeds the input limit. [Compact Main trial](engineering/whole-amp/three-board-layout/layout.html#cb186).

CB-185 · Eight more connections are routed on Power and Control. The board now has 70 opens. All six negative-bias nets reach their assigned pads. [Bias supply layout](engineering/whole-amp/three-board-layout/layout.html#cb185).

CB-184 · Power and Control now has 78 open connections. Two short traces join the bias rectifier to C28 and the filter resistors to each other. [Bias routing](engineering/whole-amp/three-board-layout/layout.html#cb184).

CB-183 · Power and Control now has 80 unwired connections, down from 85. The 5 V capacitor, bleed resistor and negative-bias filter have copper. Leave D209 unpopulated. [Layout and fault evidence](engineering/whole-amp/three-board-layout/layout.html#cb183).

CB-182 · A local 1 µF capacitor held up the PA supply during an upstream fault. It left the direct pin fault and the late input overvoltage unresolved. [PA supply and feedback fault tests](engineering/whole-amp/three-board-layout/layout.html#cb182).

CB-181 · The trial capacitor under C12 needs 85.1 mm inside the 81 mm tray. Keep all four PA reservoir capacitors on Main while checking more compact packages. [Shared-edge capacitor fit](engineering/whole-amp/three-board-layout/layout.html#cb181).

CB-180 · The Main trial fits 180 of 191 board parts by origin. Eleven still need space. The active Main keeps its 326 copper items and 116 unwired connections. [Test a full Main placement with the 47 µF feedback package](engineering/whole-amp/three-board-layout/layout.html#cb180).

CB-179 · Either shutdown wire can break and the other path still switches off the modeled 12 V bus. With both wires open, the bus recovers to 11.95 V at high line. [Separate the U4 shutdown wires](engineering/whole-amp/three-board-layout/layout.html#cb179).

CB-178 · Two separately timed detectors shut down the modeled U4 after a short disables either timing channel. A break in their shared shutdown wire still leaves U4 energized. [Give each U4 fault detector its own timer](engineering/whole-amp/three-board-layout/layout.html#cb178).

CB-177 · The Power and Control drawing now matches 58 of 128 board parts. The discharge diode connects the 5 V output to the 12 V bus. A local short at the regulator input can leave this diode off. [Capture the 5 V regulator and check its discharge path](engineering/whole-amp/three-board-layout/layout.html#cb177).

CB-176 · C301 and C311 now sit beside U1. The reverb switch trace clears the −15 V supply. All 175 pre-existing pad groups and the four auxiliary connections remain intact. Low input capacitance can still cause extra switch transitions. [Switch filter returns beside U1](engineering/whole-amp/three-board-layout/layout.html#cb176).

CB-175 · The editable Power and Control schematic now covers 48 of 128 board footprints. All 129 represented pin numbers match the board across 35 nets. Ordinary KiCad electrical checks report zero findings. [Power and Control working schematic](engineering/whole-amp/three-board-layout/layout.html#cb175).

CB-174 · Power and Control now has 85 open connections, down from 89. The −15 V output reaches JC003, U7 has a board ground return, and both regulator feed branches have new copper. [Four auxiliary supply connections on Power and Control](engineering/whole-amp/three-board-layout/layout.html#cb174).

CB-173 · The largest local-return pulse was 0.646069 V against the 0.700 V quiet limit. The remote connector return reached 1.05919 V in a matched fault test. Keep the two return resistors and filter ground together during Main placement. [Keep the mixer return at the filter ground landing](engineering/whole-amp/three-board-layout/layout.html#cb173).

CB-172 · The board now has four two-pin JST headers for the pedal and panel switches. All 179 existing pad groups survived the change. The closest plug is 1.89 mm from the rectifier courtyard. Hot service clearance and switch noise remain open. [Fit the four switch connectors on Power and Control](engineering/whole-amp/three-board-layout/layout.html#cb172).

CB-171 · The original U4 current limit starts the modeled board load at the current low-line bank voltage. A separate cutoff holds U4 off after sustained shorts. Repeated brief shorts and a failed sense path still need independent thermal protection. [Test U4 with its board loads and a separate undervoltage cutoff](engineering/whole-amp/three-board-layout/layout.html#cb171).

CB-170 · The Main schematic now carries the two 500 V mica packages. All 6,932 receiver frequency sweeps and 96 loaded tones passed at the 5% C928 grade. The closest tone has 0.00278 dB of margin. Their final board positions remain open. [Assign the two mica filter packages and check receiver gain](engineering/whole-amp/three-board-layout/layout.html#cb170).

CB-169 · All eight 12 V pads on Power and Control now connect. Its open count fell from 94 to 89. The trial U4 current limit reduces short power but stalls with one startup load and misses the low-line input target by 2.6 mV. [Connect the 12 V bypass and test regulator shorts](engineering/whole-amp/three-board-layout/layout.html#cb169).

CB-168 · All 256 charged-bank cases passed with the modeled 4 nH shared return. A separate hot bank-B test failed at 5 and 6 nH. The maximum charger current raises the failed ceramic arm’s 50 ms resistor power to 0.1154 W. [Locate the mute fault in the shared return](engineering/whole-amp/three-board-layout/layout.html#cb168).

CB-167 · The selected 0.20 Ω bulk and ceramic branches restore the quiet-mute margin in the targeted mica capacitor tests. A short across the bulk capacitor bypasses its damping resistor and reaches 41.2 A in the assumed 50 mΩ fault path. [Test the selected damping resistors at three bank short locations](engineering/whole-amp/three-board-layout/layout.html#cb167).

CB-166 · The effects-return mute exceeds 0.700 V when the fault simulation resolves a shorter time interval. Both mica grades remain trial parts. The Main routing from CB-165 is retained. [Repeat the quiet mute fault with finer time steps](engineering/whole-amp/three-board-layout/layout.html#cb166).

CB-165 · Main now has 116 open connections, down from 129. Thirteen new paths join the preamp signal and ground pads. Power and Control has 94 opens and Reverb has zero. [Route the downstream clean and drive preamps on Main](engineering/whole-amp/three-board-layout/layout.html#cb165).

CB-164 · Two 500 V mica capacitor packages cleared the isolated Main-board spacing check. Both tolerance options passed 96 mute faults in total. The narrowest quiet margin was 1.39 mV. Both parts remain trial parts. [Check the two effects-return filter capacitors](engineering/whole-amp/three-board-layout/layout.html#cb164).

CB-163 · Both footswitch inputs and both panel buttons now reach their filters on Power and Control. The native board has 94 open connections, down from 116. [Connect the channel and reverb footswitch inputs and panel buttons](engineering/whole-amp/three-board-layout/layout.html#cb163).

CB-162 · The film-capacitor trial passes the hot audio checks with 1% resistors. Both PA340 inputs still exceed their supply during sudden rail loss. [Check the return clamps, gain capacitor and feedback resistor heat](engineering/whole-amp/three-board-layout/layout.html#cb162).

CB-161 · Power and Control has 116 open connections. The two relay flyback diodes now reach the 12 V harness landing, both drivers reach regulator ground, and the reverb filter reaches the logic input resistor. [Connect the relay supply, driver ground and reverb pushbutton filter](engineering/whole-amp/three-board-layout/layout.html#cb161).

CB-160 · Power and Control now has 122 open connections, down from 133. Both relay drivers connect to their gate resistors, connector pins and flyback diodes. The shared supply and ground still need copper. [Route the channel and reverb relay drivers](engineering/whole-amp/three-board-layout/layout.html#cb160).

CB-159 · The split feedback leg cuts stored energy and differential stress. A direct rail fault still puts both PA inputs above their supply. The open-feed model now uses the four 47 µF capacitors on Main. [Check both PA inputs during rail loss and correct the cutoff reservoir model](engineering/whole-amp/three-board-layout/layout.html#cb159).

CB-158 · Five Main parts failed spacing inside their original footprints. The new 470 kΩ R922 assignment clears the rail rule. The two capacitor candidates clear the dry-output spacing in trial patterns. [Check spacing inside the unplaced Main components](engineering/whole-amp/three-board-layout/layout.html#cb158).

CB-157 · Power and Control has seven fewer open connections. R804 now feeds U5 through copper. Both reset pull-ups mount on the back through their existing holes. [Connect the logic regulator feed and clear the socket ends](engineering/whole-amp/three-board-layout/layout.html#cb157).

CB-156 · Main has eight fewer open connections. Both poles of the channel relay now reach their jacks and selector resistors. Main has 129 open connections, Power and Control has 140, and Reverb has zero. [Connect both poles of the Main channel relay](engineering/whole-amp/three-board-layout/layout.html#cb156).

CB-155 · Power and Control has 39 fewer open connections. Eleven logic nets now have complete copper paths. The hot resistor and socket extraction space still constrain placement. [Route the reset supervisor and two logic sockets](engineering/whole-amp/three-board-layout/layout.html#cb155).

CB-154 · The rail terminal now has its native package. Its body has no top-side site in the fixed Main layout on the tested grid. C923 is the last Main symbol awaiting a package assignment. [PA supply terminal fit on Main](engineering/whole-amp/three-board-layout/layout.html#cb154).

CB-153 · Ten Main parts now have checked package assignments. A 22 µF film feedback trial passes the loaded audio sweep. The unprotected PA340 inputs exceed their ratings during simulated rail collapse. [Main return capacitor and input protection](engineering/whole-amp/three-board-layout/layout.html#cb153).

CB-152 · Two 1.18 MΩ buffer bias resistors restore the normal-return level in all 16 nominal cases at 25 and 85 °C. One-percent upper-divider spread still takes the output outside the 6.40–6.60 V target. [Correct the normal-return gain on Main](engineering/whole-amp/three-board-layout/layout.html#cb152).

CB-151 · A transverse pair of stud-mounted reservoir capacitors eliminates the oversize clamp problem. The first fuse-holder arrangement projects 67.2 mm below the tray before wiring and an outer guard. The 51 mm transformer move, vent deflection, fuse coordination and speaker clearance remain prototype design checks. [Stud-mounted capacitors and fuse service space](engineering/whole-amp/three-board-layout/layout.html#cb151).

CB-150 · Main now carries both channel buffers and their divider resistors. All 55 earlier copper segments and vias are retained. Six relay connections still need copper. Three modeled high-impedance source cases miss the normal-return level target. [Socketed channel buffers on the Main board](engineering/whole-amp/three-board-layout/layout.html#cb150).

CB-149 · The revised channel mute closes on loss of the 5 V supply. A 470 Ω feed reduces the relay-motion fault pulse to 12.67 mV in simulation. A 1.46 V fault pulse remains when audio returns. Continue the fade and fault inhibit before fitting the mute. [Channel switching, loss of logic power and return of audio](engineering/whole-amp/three-board-layout/layout.html#cb149).

CB-148 · A two-switch U4 protection trial retains 13.053 V at low line with the reservoir fuses and a 40 mΩ carrier-contact allowance. In startup simulations the regulator reached at least 11.9877 V with either switch failed short. The service carrier, transient clamps and Main selector placement remain in development. No Fischer reprint is due. [Redundant cutoff on the removable regulator-feed carrier](engineering/whole-amp/three-board-layout/layout.html#cb148).

CB-147 · Two keyed reservoir connectors now have copper and matching editable schematics. A 7.8 Ω feed with four reservoir fuses gives a 13.112 V low-line floor. A direct grounded-tab mounting trial raises the U4 thermal margin to 0.646 °C. The Main send stage needs more room and a transfer mute. Keep the existing Fischer print. [Keyed Power and Control connections, reservoir fuses and U4 cooling](engineering/whole-amp/three-board-layout/layout.html#cb147).

CB-146 · A local electronic fuse and 4.7 Ω plus 3.9 Ω feed give U4 13.030 V at low line and 96.979 °C at the separate hot corner. The fault model limits both resistor loads. The 0.021 °C thermal margin, bank-lead protection, startup and turn-off spikes still need engineering work. Keep the existing Fischer print. [Local current cutoff and regulator temperature](engineering/whole-amp/three-board-layout/layout.html#cb146).

CB-145 · Two keyed plugs clear the parts in a trial layout. At 25 mΩ per external branch the 8.9 Ω feed drops below 13 V. A short at U4’s input overloads both feed resistors. The Power and Control board retains the four routed CB-144 diodes. Keep the printed Fischer guide. No cabinet or bench measurement is due from the owner. [Two keyed reservoir plugs and a short at the U4 input](engineering/whole-amp/three-board-layout/layout.html#cb145).

CB-144 · All four higher-surge rectifiers are on the native Power and Control board. The winding-connector trial gives 13.030 V at U4 with the proposed 8.9 Ω feed. Cold inrush reaches 88.40 A in the nearly lossless model. The reservoir connectors and feed fault protection remain open. Keep the current Fischer guide. [Four routed rectifiers, cold turn-on and diode heating](engineering/whole-amp/three-board-layout/layout.html#cb144).

CB-143 · A removable two-pin winding connector fits on the trial board. With the 8.9 Ω feed, the revised 144-case model reaches 13.026 V at U4 with conditioned contacts and 96.723 °C in the heat case. The connector and feed remain candidates. The five reservoir plugs still need more space. No cabinet measurements or reprint are due. [Winding plug, contact ageing and U4 feed](engineering/whole-amp/three-board-layout/layout.html#cb143).

CB-142 · The Power and Control board has five removable bank tabs and 179 open connections. Across three boards, 313 remain. The trial supply gives 13.185 V at U4 in the thin-copper case. A separate low-resistance case reaches 97.032 °C at U4 against its 97 °C limit. The proposed insulated plug exceeds its board allowance at all five sites. Continue the diode pin connections, plug clearance and cooling checks. Keep the existing Fischer print. [Routed bank and regulator supply](engineering/whole-amp/three-board-layout/layout.html#cb142).

CB-141 · The higher-surge rectifier trial peaks at 78.78 A. Its two anodes must be joined. The 8.6 Ω feed gives 13.193 V at U4 with only 0.042 °C modeled cooling margin. [Higher-surge bridge and revised feed](engineering/whole-amp/three-board-layout/layout.html#cb141).

CB-140 · The 100 VA transformer improves low-line voltage. Its turn-on reaches 78.18 A on the present nominal 75 A surge rectifiers and U4 reaches 98.14 °C against 97 °C. Continue with a higher-surge bridge and tighter U4 feed. Keep the existing Fischer print. [Loaded transformer, temperature and surge](engineering/whole-amp/three-board-layout/layout.html#cb140).

CB-139 · The two-can screw-terminal reservoir now has a wiring model and an under-tray mounting study. With the original 50 VA transformer and 5 mΩ charging paths, the original bank misses U4 by 10 mV. The stressed two-can candidate clears it by 9 mV. [Reservoir feeds and mounting study](engineering/whole-amp/three-board-layout/layout.html#cb139).

CB-138 · The Power and Control board now specifies 70 µm copper, wider rectifier traces and a routed 7.2 Ω U4 feed midpoint. It has 185 opens. The 3 mΩ-per-lead model meets the sampled voltage targets; resistance from the bank to the regulator and the four-can mounting remain open. Keep the existing Fischer print. [Native copper and supply checks](engineering/whole-amp/three-board-layout/layout.html#cb138).

CB-137 · Four ST Schottky rectifiers and both winding inputs now have six native copper connections. Power and Control has 186 opens. Copper loss brings U4 to 12.991 V against 13 V. Four 22,000 µF cans need a supported bank location. Continue the low-resistance charging path. No Fischer reprint is due. [Bridge and reservoir checks](engineering/whole-amp/three-board-layout/layout.html#cb137).

CB-136 · U7 now has an editable five-part schematic. All 11 pins match the routed PCB and KiCad found zero electrical-rule violations. The other 125 Power and Control footprints await integrated source. Keep the existing Fischer print. [U7 drawing and checks](engineering/whole-amp/three-board-layout/layout.html#cb136).

CB-135 · The large U5 sink overlaps seven footprints and a regulator reserve. The narrower option would displace five resistors. Keep the two existing sink locations and check added heat paths to the tray. No Fischer reprint is due. [Internal heatsink checks](engineering/whole-amp/three-board-layout/layout.html#cb135).

CB-134 · Eight U7 supply paths are routed. Power and Control has 192 open connections. The extra 20 mA per rail exposes a low U4 trough and excess U7 heat. A 7.2 Ω feed and separate U5 sink meet the simulated targets with 0.23 °C thermal margin. Verify internal fit and cooling. Keep the existing Fischer print. [Power PCB and thermal checks](engineering/whole-amp/three-board-layout/layout.html#cb134).

CB-133 · Separate buffered relay poles preserve normal return with send shorted. A fast startup fault still injects 3.027 V during transfer. Check a transfer mute before updating Main. [Selector checks](engineering/whole-amp/three-board-layout/layout.html#cb133).

CB-132 · A shorted C6 exceeded the channel relay’s 125 V DC switching limit. Two dividers ahead of K2 reduced the worst simulated contact voltage from 209.045 to 2.077 V DC. Check off-channel bleed, switching and startup before adopting this change. [Selector checks](engineering/whole-amp/three-board-layout/layout.html#cb132).

CB-131 · The return jack, shield grounds and ±15 V entry now have copper to U901. All 120 Main footprints match. Fifty-nine more Main parts await placement. Continue with U900, the send divider and the Power and Control supply source. No cabinet action is due. [Jacks, harness and PCB verification](engineering/whole-amp/three-board-layout/layout.html#cb131).

CB-130 · The seven-part U901 return stage is placed and locally routed on the stepped Main board. All 117 Main footprints match the schematic. Sixty-two Main parts await placement. Continue the pedal-send and jack harness, PA protection and supply integration. Keep the Fischer guide already printed. [Main placement and overload results](engineering/whole-amp/three-board-layout/layout.html#cb130).

CB-129 · Six precision feedback resistors and the optical series switch have sourced trial footprints. Twelve Main parts still need footprints. Simulated capacitive pickup on an open return cable requires a shielded return and a prototype check. Continue with native return-stage placement. [Package and jack checks](engineering/whole-amp/three-board-layout/layout.html#cb129).

CB-128 · The Main effects loop and PA340 recovery stage are in KiCad. All 110 placed Main footprints match the schematic. MIX_OUT reaches C19 and R24 on copper. Place the 69 remaining Main circuit parts and finish protection and harness integration. [Native circuit and board checks](engineering/whole-amp/three-board-layout/layout.html#cb128).

CB-127 · The Reverb connector tails gain 3.5 mm of nominal wall clearance. The two signal plugs still project over Main during insertion. Check the seated profiles and service paths while capturing the Main receiver. The routed Reverb board and Fischer gauge are unchanged. [Tray checks](engineering/whole-amp/three-board-layout/layout.html#cb127).

CB-126 · Reverb closes all 18 dry surface-spacing findings and keeps zero opens. The shortest modeled surface path is 4.1351 mm against 4.00 mm. The separate wet-fault screen, mated connector fit, Main capture and Power with Control routing remain open. [Three-board layout and checks](engineering/whole-amp/three-board-layout/layout.html#cb126).

CB-125 · The Reverb board closes all seven remaining connections. KiCad reports zero active-rule violations. A separate 4 mm surface-path comparison flags 18 locations. The mated connector and lead-to-metal envelopes, Main circuit capture and Power with Control routing remain open. [Reverb routing and connector review](engineering/whole-amp/three-board-layout/layout.html#cb125).

CB-124 · Reverb routing closes 91 of 98 open connections. The seven remaining links belong to the dry interface and the JR1/JR5 returns. Their legacy connectors have 0.84 mm pad clearance against a 2.50 mm functional screen. No owner measurement or Fischer reprint is due. [Reverb routing and copper plot](engineering/whole-amp/three-board-layout/layout.html#cb124).

CB-123 · Three native placement candidates now carry Main audio, combined Power and Control, and separate Reverb. FB-195 moves contact, low-line and covered-temperature measurements to prototype commissioning. The only owner check now is the empty-cabinet Fischer paper test. Routing, harness pinouts and populated fit are open. [Three-board placement](engineering/whole-amp/three-board-layout/layout.html).

November25 relay-latency checkpoint (VAL-048): native R341 is1k in source/schematic/PCB; the inhibit candidate requires an unadopted4.7k change, now guarded explicitly.48 coil-current cases and refined turn-off simulations show that driver-off cannot be treated as immediate contact muting. Re-enable solver failures remain recorded; full fault/audio response is unqualified. Native blocks, sockets, PCB and chassis are unchanged. Chinese purchasing/Shanghai delivery and populated fit/tool access remain open. [Evidence](brain/records/VAL-048-relay-latency-boundary.md).

November25 rail-delay checkpoint (VAL-047):192 conditional corners and384 independent current-integration comparisons support the timing calculation. Ten arithmetic/logic screens pass; a separate brief-fault hold screen fails. Sustained-fault recovery54.650–864.386ms does not guarantee a full delay after0.1–1ms faults or quiet relay switching. Exact hot limits/full-circuit timing and precision-resistor sourcing remain open; proposed33k part has zero domestic stock. KNSCHA timing capacitor has stock356/minimum1, with Shanghai checkout unverified. No native change, socket exception or fabrication release. [Evidence and next action](brain/records/VAL-047-rail-inhibit-delay.md).

November 24 transformer-option checkpoint (VAL-034): 72 cases and eight refinements compare documented 115/230V candidates in requested 120/220V modes. The only zero-flag typical-value combination retains just21.2mV negative-rail margin; no part adopted. Prepared a Chinese supplier inquiry for output/main/auxiliary winding data, dimensions and Shanghai pricing/order routes; not sent. Native circuits, functional blocks and fit gates unchanged. [Record](brain/records/VAL-034-transformer-options-inquiry.md).

November 24 supply-current checkpoint (VAL-033): corrected the auxiliary model to use the existing cold-coil screen, retaining R215. Seventy-two cases and four refinements complete; independent current accounting and eight negative controls pass. Forty-four cases still flag input-range/winding limits; maximum conditional winding RMS 0.2941 A and regulator heat 4.258 W. Rectifier/capacitor pulse metrics and the 4.3815 A nominal-plus-pilot heater inventory are recorded; complete current/copper, China procurement, populated fit and full drill access remain unqualified. Native CAD and functional blocks unchanged. [Record](brain/records/VAL-033-supply-cold-loads.md).

November 24 branch/divider checkpoint (VAL-032): seven additional Reverb square T-junctions replaced by 14 tangent arcs; 21 segments shortened, widths/pads/nets/drills preserved. Fresh Reverb DRC has zero violations and zero open connections; chained socket checks pass. Four other-board branch candidates and all-path current qualification remain open. Divider stability improves shorter endurance margins, but extended screens and exact Chinese stock remain unresolved; no supervisor replacement adopted. Mechanical receipts refreshed; populated chassis and full drill access remain pending. [Record](brain/records/VAL-032-reverb-branches-divider-stability.md).

November 23 repair checkpoint: both original dirty/5 kHz timeout cases now complete the full 0.5 s run; all 12 heavy cases complete. The matrix reaches −135.094/+97.777 V internally. [RETURN headroom experiment](engineering/whole-amp/effects-loop/return-headroom-review.md) remains unqualified: the three-OPA462 candidate completes lower-frequency cases but both 20 kHz cases fail; no RETURN substitution adopted. [Local bypass/relay PCB repairs](engineering/whole-amp/pcb-measured-r/review/local-loop-review.md) adopted on Main, Control and Reverb, with Power unchanged and functional blocks preserved. Fresh strict DRC: 234 unconnected items (nine fewer), 68 provisional-port courtyard errors, no other native violations. Reverb alone has zero unconnected items. Hole geometry inventory matches the current circuit-pad contract, but lead/tolerance qualification, ground/PE bond and native UUID reconciliation remain open. Fit remains unqualified: reference speaker needs 283 mm versus received 270 mm aperture; final populated chassis, independent rear-cover removal and actual drill access still require checks. Not build-ready. Next: qualify RETURN recovery/mixing, replace provisional ports with exact connectors, consolidate physical boards without breaking functional blocks, and complete routing/assembled fit.

November 21 researched layout checkpoint: **all four PCBs remain held for fabrication**. Compared the supplied layout repository with primary manufacturer guidance and actual native boards. Three remaining simple-bend defects repaired; all four simple-bend screens now clear. Restored five ignored check types on Main/Power/Control. Normal and strict DRC now expose the same 68 missing wire-terminal courtyards; 105/39/99/0 unconnected items remain. All 444 circuit-pad mappings pass. Found a new C353 film-versus-required-ceramic bypass discrepancy for the TPS3808 candidate. Keep the four functional blocks; no automatic layer-count or ground-plane change. [Researched comparison](engineering/whole-amp/pcb-measured-r/review/external-guidance-comparison-2026-11-21.md), [repair checkpoint and next work](brain/records/VAL-019-layout-reference-and-bounded-repairs.md), [full audit](engineering/whole-amp/pcb-measured-r/review/requirements-audit.md). Next: resolve exact U3/bypass and local relay protection, stage placement and circuit interfaces, then current/insulation rules and routing. Populated cabinet fit and actual drill access remain unverified; tool measurements are deferred by the user. No fresh simulation or physical acceptance is claimed.

Current November21 chassis checkpoint: [VAL-016](brain/records/VAL-016-service-panel-package-checkpoint.md) records received opening/height, revised panel, exact-package integration and pending assembly checks. Canonical dimensions stay in the mechanical fit register. No further ruler measurements requested at this checkpoint.

Photo intake November 20: [six received tank/meter photographs and DT9205A instructions](engineering/whole-amp/mechanical/review/received-tank-photo-intake-2026-11-20.md) are saved. Label and IN/OUT identification confirmed. User subsequently reported 76 Ω IN / 235 Ω OUT on the DT9205A 2k range, with shorted tips indicating zero. Results and limitations are in the mechanical fit register. The measured-resistance rerun and four-board integration draft are now recorded in [the November 20 review](engineering/whole-amp/reverb-600/review/measured-resistance-results-2026-11-20.md). All eight scoped simulation checks pass; AC coil data and safe drive current remain unknown.

## Purpose and current status
Continue a ChatGPT discussion as a local KiCad project on the user's Mac. Current objective (November 11, 2026): retain the original six-tube Renegade amplifier and add **solid-state-driven real spring reverb**, with a faceplate REVERB knob that adds wet to constant dry. Preserve cabinet choices, 220 V / 50 Hz mains and debounced footswitch requirements. The user also requested a PCB, BOM and build plan. See [DEC-007](brain/records/DEC-007-original-amp-solid-state-reverb.md).

The historical [v0.4 engineering package](engineering/solid-state-reverb/README.md) contains an 18-sheet integrated schematic, BOM, build sequence and a routed low-voltage reverb daughterboard. Native PCB DRC/connectivity/parity pass; the integrated schematic retains one intentional GND/PE warning. This is **not a construction release**: exact protective parts, full chosen-component amplifier simulation, purchased-part qualification and chassis fit remain unresolved. The later historical v0.5 work area contains routed Main, Power and Control drafts with native rule checks. Subsequent exact-part integration in the active `pcb-measured-r` module leaves those three boards incompletely routed; earlier passes do not qualify the active revision. Exact selected-part integration and cabinet fit are not released. See PROJECT_STATUS.md for current component and simulation evidence. The older v0.3 tube-reverb draft below is historical.

This document summarizes the visible conversation. It is not a complete transcript or engineering approval. An [editable v0.3 wired revised schematic draft](engineering/updated-schematic/README.md) now exists with native parsing/connectivity/ERC checks and limited bias/debounce reference runs; full chosen-component simulation, physical fit and design release remain pending. See [VAL-009](brain/records/VAL-009-updated-schematic-draft.md) for the exact scope. The earlier downloadable ZIP remains a three-symbol library preview; it was not overwritten.

## User-confirmed requirements

- November 21 PCB support requirement (FB-071): provide a sufficiently broad flange beneath the circuit board for electric drill/driver access. Working interpretation is a metal support flange extending beyond the PCB edge, with screws accessible without tool contact with electronics. Size against the complete tool envelope, including chuck/body, approach and withdrawal; dimensions remain unverified. Fixed cabinet attachment and independent rear-cover removal still apply.

- November 21 assembly requirement (FB-070): no chassis or control-panel mounting to the removable rear wooden cover, including secondary/shared supports. Attach mounts only to fixed cabinet structure. Keep rear-cover screws and removal path clear; removing the cover must not require releasing chassis/control-panel mounts.

- November 21 rear-slot appearance requirement: where practicable, make natural tube heater glow visible through the two oval slots in the received cabinet’s upper rear cover. Preserve the compartmentalized functional block schema. Electrical performance, shielding/protection, cooling, cabinet fit and service access take priority. No requirement to show every tube or put one behind each slot. Placement remains unverified; see [received-cabinet review](engineering/whole-amp/mechanical/review/received-cabinet-photo-intake-2026-11-21.md).
- November21 electric continuation: check hot-humbucker headroom, continue exact-part selection and finish cabinet-constrained PCB design. Include the physical panel that supports the pots: exact bushing/shaft, knob fit, spacing, thickness, anti-rotation provision, labels, mounting and wiring clearance. Preserve delivered cabinet and DEC-010 no-added-buffer decision. Final drilling depends on exact parts and actual fit evidence.
- November21 electric-input decision: retain the original J1/R1/K1 tube input with R2/R10 1M grid leaks; omit an added JFET or op-amp buffer for conventional passive magnetic single coils and humbuckers. Source/native connectivity and bounded loading calculations support this choice. Exact clean headroom and physical noise/RFI checks remain open. Acoustic buffer requirements remain separate. See [DEC-010](brain/records/DEC-010-electric-input-no-buffer.md).

- November20 socket requirement, both builds: every vacuum tube must use a proper replaceable tube socket. For the inherited four12AX7/twoEL34 arrangement, provide four suitable9-pin sockets and two suitable8-pin octal sockets. Socket mounting, heat/voltage ratings, retainers/shields as required, wiring and tube-removal clearance must be selected and included in the BOM and populated cabinet fit. Do not solder tube pins directly into the amplifier or count the glass envelope alone as the mounting envelope. Chassis-versus-PCB mounting remains an engineering choice requiring evidence.
- November20 build split: preserve the current electric build on `electric-guitar-amp`; create a separate `acoustic-guitar-amp` branch from the verified upload for an op-amp input buffer and acoustic speaker/tweeter/crossover development. The user will start a new chat for acoustic implementation after an extensive branch handoff. See [DEC-009](brain/records/DEC-009-separate-electric-acoustic-builds.md) and [BUILD_VARIANT.md](BUILD_VARIANT.md). Acoustic-specific requirements below apply to that separate build.
- November20 instrument clarification: the user primarily plays acoustic guitar and owns two guitars, one battery-powered and one battery-free. Both must be considered during input/loading, clean-headroom and speaker selection. The user identifies the guitars as Night Wish 550-D (pickup unknown) and ENYA Nova Go. Exact Nova Go variant, pickup systems and which guitar uses a battery are not yet confirmed. Battery presence alone does not identify pickup technology. A high-impedance input/buffer or sensitivity option is a proposal pending interface review; this clarification does not itself replace the original tube circuit, received cabinet or tank.
- November12 expression-pedal requirement confirmed: passive rocker-pot pedal controls wet level only; heel=dry, toe=faceplate REVERB maximum, unplugged=normal faceplate operation. Audio stays inside the amp; cable carries protected low-voltage control. Preserve the separate channel/reverb on-off footswitch. Exact pedal resistance/pinout/control circuit remain to be selected. See engineering/whole-amp/expression-control/requirements.md.
- November12 communication preference: always use aircraft-mechanic English. Use plain shop language, short sentences and concrete findings: fault, check, repair, result and work still open. Explain technical terms when needed; avoid jargon-heavy status reports.
- November 12 finish correction: yellow tweed cabinet, explicitly not black. Red tweed was mentioned as preferable then withdrawn with “but nevermind”; retain yellow as the requested finish, with no custom-red requirement.
- KiCad 10.0 on macOS.
- Adapt the amplifier for 220 V, 50 Hz mains in China. This applies to every mains-powered supply, including the relay/control supply, not to all internal circuit voltages.
- October 4 clarification: refactor the complete design for those mains conditions and simulate using the components selected for the build. Require component/model provenance, pin mapping, rated operating conditions, tolerance/load sweeps and stated model limitations before electrical design release; generic models alone do not validate a supplier-specific choice.
- Buy parts in China, preferably through Alibaba/Taobao or suitable Chinese suppliers. Hammond-branded transformers are not required; select by electrical and mechanical specifications.
- Add a real spring tank built into the amplifier. November 11 correction supersedes tube-driven reverb: use solid-state drive/recovery for simplicity; retain constant dry and add wet with the faceplate REVERB knob, not a crossfade.
- Provide footswitch operation for clean/dirty selection and reverb on/off, with debounced switching.
- Find and configure the necessary KiCad libraries. Keep custom libraries project-local and portable.
- Planning clarification, October 3, 2026: use a combo cabinet with a built-in speaker; source and deliver in Shanghai, China.
- Include low-MOQ PCB manufacture with drilled holes, actual cabinet/panel manufacturers, printable cabinet graphics, and a sleek front panel. Compare eligible delivered costs and estimate a five-unit build.
- Prefer free companion design software and reproducible computer-controlled workflows. Use the custom Circuit Design Skill Ladder for tool, evidence, automation and review routing.
- Also use the Physical Design Agent Ladder for cabinet/chassis/panel/graphics integration. The Mable 5E3 shell is the user's preferred visual candidate, subject to verified fit and current-stock construction.
- Control placement, October 4, 2026: the combo's main operating controls must be on the top or front. Both top-facing and front-facing panels are acceptable; the final choice depends on fit, access and cost. A top-facing panel near the rear edge qualifies as top-mounted. This does not establish cabinet dimensions or approve the preferred shell for purchase.
- Evaluate selling all five, including competition, cost, buyer validation and commercial requirements; actual sales, supplier contact, uploads or purchases have not been authorized by this planning request.
- The user reports some build experience and substantial test-equipment experience; provide explicit construction and test guidelines. Power target, budget, exact equipment and intended use remain open.
- Scope correction, October 4, 2026: the first milestone is one working prototype that fits the chosen box. Establish cabinet/chassis geometry and integrated fit early; complete and test the assembled combo before starting repeat builds or sales work. The earlier five-unit production plan remains a future reference. See the [active prototype plan](plans/renegade-working-prototype/plan.md).

## Source received and files to inspect
1. [Renegade Tube Amp.pptx](<Renegade Tube Amp.pptx>): original source received and visually inspected October 4, 2026. It has three raster-image slides: preamp/channel switching, power amp/power supply, and bill of materials. See [source intake](sources/original-ppt/inspection.md) for image/hash evidence and unresolved BOM conflicts. Do not treat absent editable slide text as an empty schematic.
2. The extracted `Renegade_KiCad_Library_Starter.zip` project. Previously described filenames include `Renegade_Library_Preview.kicad_pro`, its schematic, `sym-lib-table`, and `libraries/Renegade_Custom.kicad_sym`. Verify actual names and structure before using them.
3. This handoff document.
4. [User design-imperative review](<Design Imperatives/review/REVIEW.md>): seven preserved engineering-reference files with scoped findings and a consolidated evidence tracker. Apply relevant guidance to the actual circuit; derive numerical limits from chosen parts, applicable requirements and calculations. Reading a rule does not establish a passing design check.

The user was instructed to place the entire extracted Renegade folder inside their KiCad `projects` folder. Its absolute path is unknown. Do not move its libraries into the unrelated global `symbols` or `footprints` directories.

If source files are absent, request them explicitly. Do not reconstruct the amplifier from this summary or from an unrelated amplifier schematic.

The supplied original BOM specifies four 12AX7s (V1–V4) and two EL34s (V5/V6), resolving the previously unknown original tube count. The current reverb proposal adds one 12AT7 and one 12AX7, for eight tubes if retained. Source labels identify Hammond 272FX, 1650F and 193D parts; these are original identities, not approved replacements. The slides establish no measured output power, chassis dimensions or cabinet fit. Preserve their legacy supply/fuse values as source evidence while designing for the user's 220 V / 50 Hz requirement.

## Proposed reverb architecture — subject to circuit review
The user accepted the general recommendation of a full-size spring tank, an additional 12AT7 driver, and an additional 12AX7 for recovery/mixing.

The proposed common insertion region is after the effects-loop return and before the phase inverter, so the reverb serves both channels. Preserve a parallel dry path. Proposed wet path:

Send conditioning -> 12AT7 driver -> reverb transformer -> spring tank -> 12AX7 recovery -> Reverb level -> dry/wet mixing.

The final topology and all component values remain to be designed. Check send level and source loading, driver operating point and dissipation, transformer ratio and primary DC capability, tank drive requirements, recovery gain/noise, signal polarity, mix attenuation/headroom, and the phase-inverter input requirements. Do not assume the existing loop can directly drive an added stage without analysis.

## Earlier sourcing leads — NOT approved purchases
These names were proposed in the earlier chat. Availability, price, dimensions, authenticity, and electrical ratings have not been established by this handoff and must be checked against current listings and supplier documentation.

- Mable Audio MAGT0034A / L2AB3C1B: proposed full-size, two-spring, long-decay tank. The earlier response reported 8-ohm input and 2250-ohm output. Verify impedance versus DC resistance, mounting orientation, connector grounding, and dimensions.
- Shenzhen Hanlongjia 4AB3C1B replacement: alternative tank lead from Alibaba.
- Mable Audio MATR0275: reverb-transformer lead. Impedance ratio, permissible primary DC, and insulation ratings were not verified. Do not approve it on its product name alone.
- A roughly 23–25 kilohm primary / 8-ohm secondary reverb transformer was discussed as a design reference, NOT as a completed transformer specification. Validate against the actual driver operating point.
- Shuguang 12AT7 and 12AX7B: candidate additional tubes.
- Mable Audio MATR0277: possible main power-transformer lead only. The earlier chat reported a 220/230 V primary, 290–0–290 V at 220 mA, and two 6.3 V / 3 A heater windings. It was NOT approved; verify its 50 Hz rating, winding arrangement, loaded voltages, regulation, insulation, total VA rating, and the completed amp's requirements. Do not infer that independent heater windings can be paralleled.

Revisit the main power transformer only after calculating the complete amplifier's high-voltage and heater loads, including reverb and pilot lamps. Also review the existing bias supply, rectification, output transformer, choke, and the replacement control supply against the original source and chosen parts.

## Footswitch proposal and unresolved assumptions
The user typed “TLR.” The earlier assistant interpreted this as a 6.35 mm TRS connector. Treat TRS as a working assumption, not an explicitly confirmed connector specification; confirm before procurement or final connector wiring.

Proposed mapping:
- Tip: clean/dirty toggle input.
- Ring: reverb on/off toggle input.
- Sleeve: low-voltage control return.

The proposed pedal has two normally-open momentary switches. Toggle state is stored in the amplifier; the pedal is passive and battery-free. Only low-voltage control signals go to the pedal, not audio, mains, or tube plate voltage.

A proposed hardware implementation uses RC filtering and 74HC14 Schmitt-trigger debounce, then 74HC74 toggle latches and transistor relay drivers. These are candidate building blocks, not a final circuit. Choose and verify the logic supply, input protection, debounce timing, reset circuit, driver ratings, flyback suppression, relay power budget, and jack insertion/removal behavior. Prevent floating inputs and unintended toggles during power-up or unplugging.

Earlier proposed startup state: clean channel, reverb off. The original channel relays may be retained if their contacts, coil ratings, and switching behavior are suitable. Review front-panel versus pedal control behavior instead of silently eliminating manual controls.

Debouncing does not itself prevent audio pops. Design the analog switching/muting arrangement separately. Decide whether reverb-off permits tails or mutes the wet return immediately; this behavior was not chosen by the user.

## KiCad libraries and project handling
- Inspect the installed KiCad version, executable locations, project contents, and configured library tables before changing anything.
- Prefer appropriate official KiCad symbols. Earlier suggestions included ECC81/12AT7, ECC83/12AX7, and EL34; verify actual installed identifiers and every pin mapping.
- Keep custom symbols in the project and reference them using project-relative paths such as `${KIPRJMOD}`. The earlier custom library nickname was `Renegade_Custom`.
- Do not blindly trust the starter symbols, their pin types, or their preview schematic. They were not opened in KiCad or ERC-tested in the earlier chat.
- Do not assign supplier-specific PCB footprints without the actual part and dimensional drawing. Chassis-mounted parts can be documented through connectors/wiring without unnecessary PCB footprints.
- Do not overwrite global library tables, install unreviewed third-party scripts, change KiCad.app, or discard existing project files without appropriate approval and backups.

## Next work and deliverables
The user authorized delegating product specifications and related sourcing research to Claude when useful. See [DEC-002](brain/records/DEC-002-combo-shanghai-automation.md) for the recorded preference and source-evidence expectations.

Begin with a local project audit and a concise implementation plan. Then recreate the original amplifier as a traceable baseline before adding modifications. Preserve source references and mark unreadable or conflicting values as unresolved rather than inventing them.

Work toward separate sheets for the preamp/channels, power amp, mains/high-voltage/heater/bias supplies, reverb, and low-voltage switching. Keep the drawings legible and the dry/wet/control interfaces explicit. Produce the editable KiCad project, portable custom libraries, updated BOM, supplier verification notes, calculations, and a record of unresolved decisions.

Detect the installed KiCad command-line tools and use their actual supported commands for validation and exports. Inspect rendered sheets as well as netlists/ERC results. Record commands run, results, and remaining issues; never report a check as passed when it was not run. Do not suppress warnings merely to obtain a clean report.

Create a short project `AGENTS.md` that points to this handoff and preserves the key requirements. Track progress and design decisions in project files. Keep changes reviewable, with backups or version control, and update this status as work proceeds.

## Electrical review boundary
This is a mains-powered, high-voltage tube amplifier. A valid KiCad file or clean ERC report is not an electrical safety assessment or proof of correct sound/performance. Review power budgets, operating points, component voltage/power ratings, protective earth, fuse selection, mains wiring, capacitor discharge provisions, grounding, creepage/clearance, and the physical layout. Obtain a qualified tube-amplifier technician's review before energizing a build. Do not label the design construction-ready while material checks remain unresolved.

## November19 mechanical evidence update

User supplied top/side/front cabinet drawings and requested complete amplifier/speaker/tank fit review. All three are reviewed in engineering/whole-amp/mechanical/review/fit-review.md. Cabinet remains yellow tweed; no purchase/drill/layout release. Current board area fails a single-plane top footprint screen; speaker candidate bolt pattern mismatches. Exact quoted tank identity is unresolved because Mable MAGT0046 text and3spring chart conflict. Use the canonical mechanical fit-register.json and tank-specifications.md before PCB/chassis changes. Do not reuse a supplier title as an electrical specification.

November16 global user architecture decision: apply ICM to this project. The mechanical module now has a contract, one canonical register, separate source evidence, checking/rendering factories and review products. This scoped update does not claim the entire older workspace has been restructured.

## November19 user correction — cabinet delivered and fixed

The cabinet is already in the user's possession. The amplifier, speaker and spring tank must be designed to fit this actual yellow-tweed cabinet. Treat the existing board dimensions and incompatible part candidates as replaceable drafts; do not suggest changing the cabinet or repeat cabinet purchasing/stock gates. User has already requested the tank datasheet several times. Further supplier requests are not the default next step: use published evidence and, if the tank is on hand, identify/measure it with an unpowered bench procedure. Actual received-unit measurements override unclear catalogue dimensions. Preserve the original six-tube circuit, wet-add reverb and expression function while revising physical implementation.

November19 arrival clarification: user confirms BOTH cabinet and reverb tank are here. Exact tank label and basic actual cabinet clearance checks remain to capture. Provide simple ruler/tape instructions; no volume measurement is needed.

## November19 seller-confirmed received tank interface

User relayed seller confirmation:3springs,input600ohm,output2250ohm,medium decay,input insulated/output grounded,no lock,horizontal/open-side-down. This supersedes800/2575 as the tank design basis. Tank and cabinet are already on hand. The reply does not establish exact body dimensions, DC coil resistance, impedance test frequency or drive current; do not infer them from a similar model code. Historical800/2575 simulations are reference runs, not verification of this tank. Record: engineering/whole-amp/mechanical/review/tank-specifications.md. Continue physical identification/low-level characterization, not repeated datasheet inquiries.

## November19 implementation checkpoint — received tank

The current new schematic revision is engineering/whole-amp/reverb-600/cad/Renegade_220V_Reverb.kicad_sch. See its review/review.md and VAL-013 for scoped checks. R6011M/R602100k attenuate send; R612100k carries passive dry; new R6181M adds wet after C607/R617 at WET_AC. Tank interface600/2250 is recorded. Fixed insertion loss is documented; dry remains independent of wet knob/mute. Original13 amplifier sheets preserved. Historical PCBs do not implement this change; new pcb-measured-r drafts reconcile current nets and selected packages, with routing complete only on Reverb. Parts selection now117positions; cabinet fit, expression control, exact remaining parts and full qualification remain open. User-supplied driver articles are technical reference, not a request to return to tube-driven reverb.

## November20 project memory and measurement checkpoint

User requires project-wide ICM records and continuous feedback/decision capture. Follow brain/rules/feedback.md at startup, during work and before handoff; use brain/catalog/WORKSPACE.md for current material ownership. User requests aircraft-mechanic English and clear separate steps for each measurement. First reported A-front/A-rear widths are saved only as current dimensional evidence in engineering/whole-amp/mechanical/fit-register.json; B depth subsequently reported; both opposite speaker-hole spacings subsequently reported and compared in the mechanical review. A record update is not fit release.

November20 mechanical comparison: user-reported speaker pattern is294mm on both opposite pairs, conflicting with the drawn312mm circle. Received measurements govern selection; retain drawing evidence and all unresolved hardware/cutout/depth clearances. Canonical values remain in the mechanical fit register.

November20 subsequent speaker measurements supersede treating294mm as exact: three adjacent spans210mm implyabout297mm circle if square; tape diagonals remain294mm. Preserve all readings and uncertainty. Preliminary selection can proceed; final template/trial fit resolves mounting. No tangent measurement or further repeated tape refinement is requested now.

November20 received tank label captured in mechanical fit register: M8EB2C1B / R2610270015. Treat second marking as unidentified serial/production code. Supplier product page and drawing found, not a complete electrical datasheet; no automatic change from seller600/2250 basis to other brands'800/2575 values.

November21 interference/routing requirement (FB-075): reduce EMI/RFI through coordinated chassis, harness, return-current and PCB design. Preserve functional blocks and independent rear-cover/tool access. Size traces, vias, pad necks and wires from current, startup pulses, copper thickness, temperature and voltage drop; use45-degree bends or smooth arcs. See [routing requirements](engineering/whole-amp/pcb-measured-r/routing-requirements.md). No EMI or ampacity qualification is implied by DRC.

## Effects-loop execution handoff — 23 November 2026

November 23 effects-loop execution: FB-101 authorized the reviewed plan. [First integrated simulation pass](engineering/whole-amp/effects-loop/review.md) saved 74 reference AC cases, 108 separate-SEND branch cases, four nominal transients and two timestep refinements. Corrected ideal-transformer feedback polarity; checked refined amplitudes agree within 0.046%. A simple return buffer changes wet level by −2.26/−6.88 dB and is not a transparent replacement. Separate SEND branch is promising in an ideal-follower model (maximum checked internal change 0.134 dB). One heavy-overdrive case still fails convergence. No native PCB/circuit change or fabrication release. Next: resolve large-signal model and return recovery/mix headroom, then exact parts and native integration.

## 23 November 2026 — effects-loop model correction and next action

See [solver review](engineering/whole-amp/effects-loop/solver-review.md) and [DEC-014](brain/records/DEC-014-effects-loop-optical-review.md). The fixture now offers an optional EL34 fractional-power domain guard; source model files remain unchanged. Legacy failure is reproduced, four normal-signal comparisons agree within 0.00002%, and ten of twelve heavy cases complete. Dirty/5 kHz at both tested rails remains time-limited. Selected heavy internal signal reaches approximately −80/+66 V. A separate padded TI OPAx134 SEND model completes six AC and four limited transient/short cases after a documented initial-solution correction. This does not qualify faults, startup, thermal limits or a return circuit. Keep existing relays, passive wet mix intent, functional blocks and 220 V build identity. No additional tube or native topology adoption in this pass.

Next engineering action: resolve remaining nonlinear cases and ideal-transformer limitations; design protected HV recovery with the same dry/wet/spring-send interfaces; then exact China parts, readable native schematic and routing. Existing unrelated native/mechanical work remains in the working tree and was not silently included in the simulation checkpoint. All boards/panel remain held for fabrication; independent rear-panel removal and actual drill-envelope verification still apply.

## November 24 execution checkpoint

November 24 ordered execution (FB-103): [remaining-work queue](plans/renegade-working-prototype/tasks.md) now separates 18 tasks, acceptance evidence, owner choices and physical inputs. T01 baseline verified; T02 repaired 182 native schematic links on four PCBs with every non-path byte unchanged. Native reload, independent path/pad audit and idempotent recheck pass. Next T03: explicit protective-earth/signal-ground contract; then full-amp/RETURN envelope. Still 234 unconnected items and 68 provisional courtyards from the geometry-identical prior DRC; no new routing or fabrication release. Budget input requested; actual drill dimensions remain deferred.

Budget policy, November 24 (FB-104): keep the prototype economical without sacrificing suitable quality; avoid boutique/hi-fi parts premiums. No numeric spending cap or purchase approval was supplied. Use reliable guitar-amplifier-grade parts, retain required electrical/thermal/mechanical margins, and present material cost/performance tradeoffs. [Quantity-one planning allowance](engineering/component-selection/evidence/prototype-cost-allowance-2026-11-24.md) is an engineering estimate, not a quote or owner commitment.

## November 24 mains and panel scope update

FB-106 supersedes the earlier multi-voltage deferral: include selectable 120 V / 220 V operation in the active electric build; plan validation at 120 V/60 Hz and 220 V/50 Hz. [DEC-015](brain/records/DEC-015-switchable-mains.md) owns transformer/selector/fuse/harness and dual-setting qualification gates. Existing 220 V native CAD is not yet a dual-voltage implementation.

FB-107: use the supplied [warm-gold fine diamond texture](engineering/whole-amp/mechanical/evidence/gold-panel-reference.md) as visible chassis/control-panel appearance direction. Material/thickness/finish remains to be selected for cost, durability, readable labels, flat fastener seats, bonding and the existing service/fit requirements.

FB-109: target approximately **25 W output**, keeping size and cost down. This is a design objective, not a verified clean-output rating. Report output into the specified load at defined frequency/distortion conditions, including 1% and 5% THD points and onset of clipping, before stating an amplifier rating. No 40–50 W redesign requested.

FB-108 adds the [TIG-bead/heat-colour panel reference](engineering/whole-amp/mechanical/evidence/tig-panel-reference.md) as an alternative or accent, not a final finish selection. Preserve flat control/label/fastener areas and independent service access.

November 24 engineering checkpoint: [grounding proof](engineering/whole-amp/reverb-600/review/grounding-review.md) closes T03 logical connectivity only; physical earth hardware remains open. [Power-target review](engineering/whole-amp/effects-loop/power-target-review.md) records the near-25 W reference and numerical refinement. T04 stays active until real-transformer behavior and remaining envelopes are qualified; no RETURN circuit or native PCB change is adopted.

## November 24 output-protection engineering checkpoint

Socket-local R41/R42 are now4.7k/minimum10W; exact package and thermal/voltage/pulse qualification remain open. Ten coupled-model stress cases complete with104 evidence checks. Revised near-target output24.536W near5% modeled distortion; do not reuse the former1k/ideal-transformer25W/1.77% figure as current performance. Functional blocks, nets and board geometry preserved. See [VAL-021](brain/records/VAL-021-output-protection-and-cad-route.md) and [protection review](engineering/whole-amp/effects-loop/protection-review.md). Independent rear-cover removal, actual drill access, real magnetics, dual-mains corners, protected RETURN and all physical release gates remain. No manufacture/purchase approval implied.

## November 24 transformer/feedback and fit checkpoint

FB-112 authorizes continued transformer/feedback, PCB and chassis work, ICM capture and GitHub checkpoint. Actual drill dimensions deferred until November25; access remains pending. [Feedback diagnosis](engineering/whole-amp/effects-loop/feedback-review.md) retains independent magnetizing/leakage parameters,83 AC cases,18 terminal checks,five full0.5s diagnostics and HF-resolved negative control. Coarse transient completion can hide oscillation; no tested compensation candidate adopted as a universal fix. China-source exact magnetics data is still needed. Current native circuit/PCBs and functional blocks are unchanged. [FreeCAD board-fit diagnostic](engineering/whole-amp/mechanical/review/board-fit-review.md) verifies board/16-hole solids and STEP transforms, not populated chassis or manufacturing clearance. Construction/flange trial fails41mm in width and20mm in depth;196 native footprints have no3D model. Repack around exact parts while preserving fixed-cabinet mounts and independent rear wood.

## Treble retention for occasional acoustic use — November24

FB-113: user says treble matters because an acoustic guitar will likely also be played through this electric build. Preserve usable treble when qualifying feedback compensation, RETURN and speaker selection. Report changes at5,10 and20kHz across Presence settings rather than hiding instability with an unexplained low-pass change. No numeric flatness/bandwidth requirement, pickup type, tweeter/crossover or new dedicated acoustic architecture is inferred. The separate acoustic branch remains distinct; this requirement applies to the current electric build.

## November 24 loaded-winding and capacitor fit checkpoint

November 24 loaded-winding/capacitor checkpoint: [VAL-023](brain/records/VAL-023-loaded-feedback-capacitor-fit.md) records 87 loaded-tap AC cases, four HF bursts and 312 passing evidence checks; 42 cases fail the engineering response screen and no compensation is adopted. Corrected P057 mixed part metadata: all four native power-capacitor footprints have incompatible row pitch for CRC FC6136; two centered maximum-body pairs overlap by 0.95 mm. Native circuit/boards remain unchanged. Exact magnetics and capacitor footprint/placement resolution are next; fabrication and populated fit remain held, drill envelope pending November 25.

Preserve the current functional-block interfaces and native compensation until actual transformer/load evidence supports a change. Correcting the FC6136 coverage entry does not select the part or replace its incompatible Panasonic native footprints. Exact lead/tolerance/support, revised placement and populated service access remain required. No supplier contact, order or manufacturing upload performed.

## Through-chassis goal, Shanghai sourcing and socketed devices — November 24

FB-114 sets the active goal through all six scopes in plans/renegade-working-prototype/through-chassis.md, including populated chassis fit and service access. All remaining purchase items require Chinese-site purchasing and Shanghai delivery evidence. Existing received cabinet/tank stay fixed. This authorizes engineering and GitHub checkpoints, not orders, supplier contact or manufacturing release.

FB-115 requires exact available parts to drive the schematic and PCB. Select/evaluate physical and electrical interfaces before freezing dependent circuit values or board layout; requalify substitutions. FB-116 requires all ICs (including regulators, supervisor and any added effects-loop chips) and all six tubes to be socketed and replaceable. Prefer through-hole packages; any SMD adapter must be a qualified removable assembly with controlled pinout, electrical spacing, retention, thermal behavior and clearance. Continue necessary simulations with explicit assumptions and physical verification gaps. Do not treat a generic socket symbol or simulation pass as proof of suitability.


## November 24 socket and regulator-bypass checkpoint

All current IC/tube references now have explicit socket qualification gates in `engineering/component-selection/socketing/socket-plan.json`. C212 is corrected to47µF/50V aluminium per ST L79 local input guidance, with P127 selecting EEUFR1H470. Native connectivity/geometry are preserved; the provisional3.5mm footprint must still be replaced for the2.5mm part. See `engineering/whole-amp/aux-supply/review.md`. Supplier stock observations are dated evidence, not purchase or Shanghai delivered-price confirmation. No native socket implementation, complete supply simulation, populated fit or fabrication readiness is claimed.

## Socket clarification — November 24 (FB-117)

Actual sockets under DIP ICs remain the default for serviceability. The user permits a component-specific exception if socketing materially harms operation. Document the affected device, electrical/thermal/mechanical evidence and mounting choice; no silent blanket exemption or convenience-only removal. All tubes retain proper replaceable sockets. No exception has yet been adopted. This qualifies the earlier unconditional IC requirement in FB-116. See [socket policy](engineering/component-selection/socketing/policy.md).

## November24 routing and drill clarification — FB-118–120

Every copper path must meet its actual continuous/transient current, stackup, heating and voltage-drop budget, including neckdowns, vias and shared returns. Zero simple-bend findings does not clear branch or pad-entry geometry; the U12 square T is tracked for correction. Received chuck diameter is46mm; canonical partial tool dimensions live in engineering/whole-amp/mechanical/fit-register.json. A2mm radial handling allowance is proposed, not measured. Full drill access remains pending; rear wood must remain independently removable.

## Panel connector checkpoint — 24 November 2026

[VAL-035](brain/records/VAL-035-panel-connector-interface-audit.md) records ten circuit-derived pot interfaces (thirty terminals), preserving block ownership. Two existing pot-to-pot nets need Main-board nodes for individual PCB plugs; current wire pads/generic JR4 are not the completed harness. Manufacturer tooling evidence adds the missing 1.42 mm minimum insulation diameter and resolves tool/contact applicability. Native board hashes are unchanged; nominal candidate drilling and mapping controls pass. Exact wire, full mating geometry, fault-voltage review, Shanghai procurement and physical assembly remain open. Continue connector qualification and three-board integration while the transformer inquiry awaits sending approval; no mail/order sent.

November 24 wire/contact checkpoint: [VAL-036](brain/records/VAL-036-wire-contact-tolerance.md) adds four full-tolerance wire screens. Shanghai Shenyuan stranded 24 AWG fits the proposed contact/tool diameter range; 20/22/26 AWG alternatives fail. Exact small-order identity, Shanghai delivery, crimps and per-net insulation/cable loading remain open. The exact RS China precrimp lead is unavailable; no substitution adopted. Native board hashes and circuit mapping remain unchanged; scoped ICM/checks pass. Continue harness qualification and populated three-board integration. No manufacturing release or order.

November 24 cable-loading checkpoint: [VAL-037](brain/records/VAL-037-panel-cable-loading.md) records 36 baseline settings, 504 loaded cases, eight individual-pot comparisons and two frequency-grid refinements. High-impedance treble/volume/gain/master paths require placement close to their associated circuitry; 10 pF per lead already exceeds a proposed 1 dB budget at many settings. No physical cable-length allowance is inferred. RC/topology controls, input/native preservation and scoped ICM checks pass. Actual cable matrix, insulation/fault limits, independent control corners and RV9/RV602 remain open; preserve three-board/block architecture and rear/drill access. No new buffer, wiring adoption or release.

November 24 remaining-branch checkpoint: [VAL-038](brain/records/VAL-038-remaining-branch-repairs.md) adopts one Power and three Control repairs: twelve shortened segments and eight tangent arcs, preserving widths, nets, pads, drills and component/mounting geometry. Native DRC/open-net findings unchanged (Power12/39, Control13/79); socket/netlist/drill checks and scoped ICM pass. All four boards now have zero flagged right-angle endpoint branches outside pads/vias; full corner/current review remains open. FreeCAD board/socket native and STEP diagnostics refreshed successfully, but populated three-board/chassis and full drill access remain unqualified. No new purchasing dependency or fabrication release.

November 24 power-film checkpoint: [VAL-039](brain/records/VAL-039-power-film-sourcing-and-tolerance.md) adds an exact Panasonic fallback with RS China stock/price and delivery-policy evidence. Four cost RMB415.40 including tax at the observed tier. Nominal native pitch matches, but a permitted rigid-lead tolerance witness fails1.8mm holes; four maximum-body gaps are9.05mm against10mm recommended. CRC compatibility remains unresolved. Read-only package checks/controls pass; no native change or part adoption. Next: insertion/terminal/support specification and power-block placement, while full drill access remains pending beyond46mm chuck. No fabrication release.

November 25 RETURN continuation — [VAL-040](brain/records/VAL-040-return-supply-diagnostics.md): isolated floating-rail outputs resolve completion of the previously failing 20 kHz fixture while retaining local 100 nF bypass; ten regression cases and two refinements complete. This does not select three OPA462 ICs or new supply rails, qualify the original fixture, or close the existing wet-mix conflict. Retain functional blocks and original native CAD. Next qualify required recovery/source impedance and a lower-cost discrete candidate with exact China-sourceable parts. All six through-chassis scopes remain active; 46 mm chuck is known, full tool geometry pending.

November 25 loop-behavior decision pending — [VAL-041](brain/records/VAL-041-return-port-behavior.md) quantifies source-impedance and dry/wet changes. FB-121 requests diagrams of all three proposed behaviors; it does not accept a consistently buffered or compensated topology. See [signal-path options](engineering/whole-amp/effects-loop/signal-path-options.md). Preserve current native circuit and functional blocks pending this choice; no extra tube or insertion relocation is proposed. Independent device/China procurement, voltage envelope and physical qualification continue.


November 25 control decision (DEC-016): user approved consistent buffered effects/bypass option 1 and requested a dedicated reverb expression jack plus PANEL / EXPRESSION toggle. Current RV602 is 100k logarithmic audio; direct remote extension is not adopted. Protected low-voltage selection with transition smoothing is the proposed implementation. New replacement wording suggests independent pedal range rather than the earlier knob maximum; exact interface, parts and native circuit/PCB integration remain pending. See engineering/whole-amp/expression-control/selector-review.md.


November 25 expression checkpoint (VAL-042): standalone wet gain-cell candidate tested in29cases (28complete; ±12V transient timeout retained). Nominal ±15V sampled THD≤0.05628%,81evidence checks pass; offset trim reduces sampled control-dependent DC spread from1.22185V to3.181mV. TI SOIC candidate has a dated Chinese stock observation; exact socketed carrier and full protected pedal circuit remain pending. No native integration or six-scope completion. Next: resolve low-supply solver behavior and build real bias/pedal protection before integrated wet/dry and physical checks.

November 25 sourcing clarification (FB-126 / DEC-017): include Taobao and Pinduoduo for small quantities when another supplier has excessive MOQ. Preserve exact manufacturer/MPN/package and quality evidence; generic substitutes require their own qualification. Compare delivered prototype cost and Shanghai availability. This adds purchasing routes, not order or supplier-contact authorization.

November 25 expression follow-up (VAL-043): nine causal cases diagnose the earlier ±12V timeout as an impossible model operating point; corrected starts agree across seeds and timestep refinement. Practical PNP/mirror bias candidate:24cases,17complete and7failed OP cases retained; nominal1kHz THD about0.05901%, control ramp reaches off.133evidence checks pass; low-current direct solves, trim margin, thermal offsets, protected pedal, sockets and native integration remain open. Exact Diodes candidate has Chinese LCSC608stock/MOQ1; marketplace alternatives now included by FB-126. Native boards and functional blocks unchanged. All six scopes remain active.

November25 expression trim/isolation checkpoint: [VAL-044](brain/records/VAL-044-expression-trim-isolation.md) records33 trim cases, five isolation cases and failed267-node continuation.150k feed moves nominal trim to56.980% travel; seven OP failures remain, including a new±12V midpoint failure. An isolated controller OP reported success but moved2.38756V on settling, so future acceptance must check stationary behavior.152 evidence checks pass; circuit qualification remains false. Bourns trim candidate has LCSC China9831stock/MOQ1; Hotone manual verifies10k expression tip-wiper wiring. Exact Shanghai checkout, protection, startup, sockets and populated fit remain open. Native CAD unchanged; no release/order.

November25 stationary-controller checkpoint: [VAL-045](brain/records/VAL-045-expression-stationary-dc.md) resolves the sampled direct-OP failures with explicit settling:24cases and107evidence checks pass. Time refinements agree; weak-shunt dry-end ABC sensitivity27.071µV remains explicit. Cold-start, protected pedal, integration, socketed parts, Shanghai purchase and populated fit remain open. Four native boards unchanged; no six-scope completion or manufacturing release.

### 2026-11-25 — VAL-046 final wet mute

K3 spare NC contact now grounds WET_AC when deenergized. Native circuit/schematic/reverb-board delta is exactly K3.11 and K3.13; no new BOM part or moved footprint/mounting hole. Fresh reverb DRC0/opens0, ERC existing1 unchanged; 39/39 scoped evidence checks pass. Eight expression rail-sequence diagnostics retain two solver failures and large fault excursions: automatic analog-rail inhibit and quiet startup remain open. Exact China C128021 listing reports stock/minimum buy1; Shanghai checkout is not verified. See engineering/whole-amp/expression-control/final-mute-review.md and brain/records/VAL-046-final-wet-mute.md. All six scopes remain active; not build-ready. Next: protected rail monitor/control interface, then expression native integration and populated fit.

### 2026-11-25 — analog-rail monitor candidate

The follow-on LM393P rail-inhibit budget enumerates10,240 endpoint cases;4/7 screens pass, with three threshold failures retained. It is not adopted. TI SLCJ016 contains an LM2903B model despite its LM393 download label, so no classic-part transient qualification was inferred. C5209 domestic listing has minimum buy1, with differing raw stock fields retained. See engineering/whole-amp/control-switching/rail-monitor-review.md. Next: improve the reference/ratio budget using exact China-sourceable parts, prove gate loading and fault timing, then integrate only after native gates.

### 2026-11-25 — corrected rail limits and buffered candidate

The earlier rail-monitor calculation used25°C bias/output-low limits; corrected full-temperature limits reduce it from4/7 to3/7. A reduced-impedance candidate reusing spareU1E passes11/11 conditional static checks with2,004 independent nodal comparisons. No schematic/PCB change. Exact resistor stock, clamp temperature behavior, startup/release timing and NPN selection remain open. See engineering/whole-amp/control-switching/rail-monitor-buffered-review.md. All six scopes remain active; manufacturing held. Next: source or requalify the precision resistor set, then qualify the complete fault-inhibit interface before native integration.

### 2026-11-25 — passive wet-fault checkpoint

[VAL-049](brain/records/VAL-049-wet-fault-transfer.md) retains30 AC/120 transient cases and six independent SPICE runs; eight scoped screens and the module ICM check pass. A47kΩ/fast-shunt proposal has small dry/treble effects but leaves the initial imposed fault spike, so it is not adopted. Exact Chinese J113/MMBFJ113 listings are recorded; physical sales quantity and Shanghai checkout remain pending. Native CAD, blocks and mounting geometry are unchanged. Next: establish rail-warning lead time against valid audio headroom before choosing a fast-mute circuit. All six scopes remain open; no fabrication release.

### 2026-11-25 — audio headroom and precision monitor

[VAL-050](brain/records/VAL-050-rail-headroom-precision.md) rejects the former monitor against the retained10Vpeak target. A separate REF5050AIDR/LM393BIDR candidate passes14 conditional static screens with2,000 independent nodal comparisons; exact domestic stock supports small quantities. Minimum warning margin about0.27V gives only0.123ms in the isolated100mA capacitor screen. Full reference/logic sequencing, actual mute response, resistor/socket sourcing and Shanghai checkout remain open. Native boards/blocks/fit unchanged; all six scopes remain active. Next: complete startup/power-down mute interface and exact removable parts before native adoption.

### 2026-11-25 — auxiliary hold-up and advance-mute boundary

[VAL-051](brain/records/VAL-051-auxiliary-hold-up.md) records134 primary cases,28 targeted transformer comparison cases and five timestep refinements. The25VA/6800µF supply fails the hypothetical20ms allowance at low winding voltage (2.647ms); the50VA reference reaches29.552ms minimum across24 shutdown cases but requires up to6.617W conditional regulator heat removal. Independent discharge checks, six corruption controls and scoped ICM pass;22 native CAD files unchanged. Chinese stock is observed for regulator candidates; the25VA transformer is out of stock and the50VA Chinese route is unverified. Next: actual secondary-loss detector and contact timing, then exact transformer/capacitor/socket/thermal qualification and populated three-board fit. All six scopes remain active; no purchase, supplier message or fabrication release.

### 2026-11-25 — secondary-loss detector checkpoint

[VAL-052](brain/records/VAL-052-secondary-loss-detector.md) adds84 loaded-supply cases,48 finite interruptions and four half-step repeats. Conditional shutdown reserve is3.735ms after the provisional relay/logic allowance; all four finite outages losing headroom assert early enough (6.810ms minimum reserve). Five short restart pulses and a restore-chatter trace remain unresolved. Independent nodal/RC/corruption checks preserve22 native CAD files; scoped ICM is clean. Candidate REF5 bleeder becomes7.5kΩ to accommodate added detector loading; no native adoption. Exact Chinese diode/film/comparator stock recorded, but resistor/socket/transformer/capacitor selection and Shanghai checkout remain open. Next: slow brownout and full reference/logic sequencing, then actual mute/contact qualification and populated three-board fit. All six scopes remain active; not build-ready.

### 2026-11-25 — brownout warning window

[VAL-053](brain/records/VAL-053-brownout-warning-window.md) records32 gradual-collapse cases and32 raw-warning repair trials, with three timestep repeats. The baseline has20 raw-reserve timing failures (14 in a simplified combined audio-rail model). The repair meets conditional timing but fails healthy-enable in eight low-line/endurance cases, so it is not adopted. Independent node/discharge/hash checks preserve22 native CAD files. A single-piece Chinese KNSCHA capacitor route is documented; source limits and physical fit remain open. Next: bounded faster K3 release/suppression, exact supply/load window and full power sequencing before native integration. Functional blocks remain intact; all six scopes and populated three-board/drill checks remain open. No manufacturing release or purchase.

### 2026-11-25 — VAL-054 faster K3 clamp candidate

STSMBJ16A-TR drain-to-ground with both ordinary flyback paths removed reduces the bounded5%-coil-current screen to7.446ms. The separate2.94k raw-warning trial passes32 loaded brownouts, with163.49mV minimum healthy-enable margin and only0.480ms conditional timing reserve. Numerical integration, four SPICE cross-check runs, an ordinary-diode negative control, source/hash checks and91 unchanged native/source CAD identities support the evidence. ICM clean; earlier failed trial preserved. Exact Chinese C133672 stock8873/minimum1/conversion5 and domestic Shanghai route documented. No native adoption or purchase. Next: combined reference/startup/inhibit sequencing and contact/harness timing, then exact parts, routing and populated three-board fit. All six scopes remain open; not build-ready. See brain/records/VAL-054-fast-k3-clamp.md.

### 2026-11-25 — VAL-055 shared control input interface

The shared reference/logic candidate now has a 10 kΩ/100 kΩ U1E input divider and 49.9 kΩ U1F series limiter. Twelve scoped screens pass; 192 RC corners retain at least 50.549 ms hold after a full 2 ms fault. Independent SPICE/RC checks and 91 native identities pass. An equal-10k trial fails the phantom-supply screen and is retained; available Yageo Chinese SKUs replace an out-of-stock 47 kΩ candidate. Native audit found C301/C311 directly on logic inputs, so whole-board power sequencing remains unqualified. Next: repair those debounce input-current paths, verify collapse/button timing, then consolidate readable native control CAD and continue three-board populated fit. See brain/records/VAL-055-control-input-backfeed.md. All six scopes remain open.

### 2026-11-25 — VAL-056 native debounce input protection

R304/R31410k now separate C301/C311 from U1 inputs in source, readable native schematic and Control PCB. Exact Yageo C95204 Chinese stock route is retained; no checkout claim. Complete native XML delta and20 protected-file checks pass; all prior Control geometry/holes/copper retained except two pad nets. ERC1 and Control DRC13/79opens unchanged.1,536 passive timing cases and8ngspice witnesses pass; maximum added response change0.5953ms. Scoped visual and ICM checks pass. Whole power sequencing remains unqualified (combined loose phantom bound1.576V); existing capacitor schematic/source/board footprint mismatch is next. Then finish reference/relay sequencing, remaining native routing and populated three-board fit. All six scopes remain open; not build-ready. See brain/records/VAL-056-debounce-input-repair.md.

## November 25 — VAL-057 film identity parity

[VAL-057](brain/records/VAL-057-film-capacitor-parity.md) synchronizes 15 adopted film capacitor identities across source and four native sheets. All144 named net partitions,236 component identities apart from declared hidden metadata,18 rendered pages and four unchanged boards pass preservation checks; ERC remains one existing finding. ICkey has a matching 100nF mainland listing; its 1uF listing has a package contradiction, and direct LCSC stock refresh failed. Shanghai checkout is unverified. C351–C353 native ceramic implementation is preserved; stale committed P076 coverage and a missing evidence pointer are next. Full power sequencing, circuit integration/routing and populated three-board/drill fit remain incomplete; no fabrication release.

## November25 — VAL-058 bypass selection record repaired

[VAL-058](brain/records/VAL-058-bypass-selection-parity.md) resolves stale P076 film coverage to the already adopted Yageo CC0805KRX7R9BB104 ceramic and replaces the missing evidence pointer with a dated manufacturer-backed record. Source/schematic/Control board identities agree; all23 native files are unchanged. Chinese LCSC identity verified, live stock/Shanghai checkout unverified. Next is complete power sequencing, including phantom-power handling and C351 ground-return preservation when U1F is reused; remaining native routing and populated three-board fit follow. All six scopes remain incomplete.

## November25 — ground-plane clarification

[VAL-059](brain/records/VAL-059-ground-plane-audit.md): all four native boards currently contain zero copper-zone definitions. Broad continuous low-voltage reference planes, deliberate noisy-current returns and HV keepouts remain to implement after T03 GND/PE/interboard return mapping. No grounding completion or fabrication release is claimed.

## November25 — VAL-060 ground-plane voltage hold

[VAL-060](brain/records/VAL-060-reverb-ground-plane-voltage-hold.md) checks a Reverb B.Cu candidate with one14,061.69mm² filled region, exact original-object/drill preservation and0strict DRC/0opens. It is not adopted: native FX_RETURN/dry interfaces carry tube-level swings; prior overload evidence reaches−135.094/+97.777V, invalidating blanket low-voltage classification and global0.25mm clearance as qualification. All31 active native/source/settings files remain unchanged. Next: correct JR1/JR5 voltage metadata, derive normal/transient/fault envelopes and C607 differential stress, qualify connectors/spacing, then implement domain-aware planes. T03 logical earth bond is already complete; populated returns/China sourcing/three-board fit remain open. All six scopes remain incomplete.

November 25 interface-voltage checkpoint (VAL-061): JR1/JR5 low-voltage metadata and the Reverb LV legend are corrected without electrical/copper/drill changes. Native parity preserves 144 nets, 236 components and 18 rendered pages; ERC remains one existing finding and Reverb DRC/opens remain zero under existing rules. 72 passive stress solves distinguish C607 audio (1.194 V maximum differential) and conditional startup (22.536 V) from a C6-short available-rail bound (153.422 V, exceeds 63 V rating). This is a declared screening model, not hardware or insulation qualification. Ground pour remains held. Next: exact China-sourceable coupling/protection, real clamp/rail injection, voltage-specific connector/clearance rules, then plane/routing and populated three-board fit. All six scopes and Shanghai procurement remain incomplete. [Review](engineering/whole-amp/reverb-600/interface-voltage/review.md).

## 25 November 2026 — VAL-062 C607 coupling repair

C607 is now exact KNSCHA MPP105J2W10KN22605 1uF/450V polypropylene, with a manufacturer-derived 10mm-pitch footprint, two 1mm round holes and local 45-degree escapes. ICKey China lists minimum one, ¥0.7282 at the one-piece tier, mainland delivery; exact Shanghai checkout remains open. See engineering/component-selection/reverb-coupling/review.md and brain/records/VAL-062-reverb-coupling-capacitor.md. Native comparison preserves 144 nets, 236 identities and 18 schematic page rasters; one unchanged ERC finding, zero Reverb DRC/opens under existing rules, 136 other drill hits unchanged. No ground pour or voltage-spacing qualification claimed. Next: D601/D602 input clamp/rail injection, then voltage clearances and plane; hand-forming, fabricator tolerance and chassis height remain gates. Two pre-existing missing candidate rows, AO3400A and MFR0W4F8200A50, are now restored with exact identities and unknown domestic price/MOQ marked null; selected-BOM generation succeeds while retaining procurement holds. All six build scopes remain incomplete; no procurement/fabrication release.

## 25 November 2026 — reusable functional-block datasheets (DEC-018)

User requires final reusable, orthogonal functional blocks with their own datasheets: operating/supply/current/loading characteristics, required and preferred companion interfaces, revisioned schematic/PCB/BOM/evidence links and a block-to-block compatibility matrix. Document shared supply/ground/control dependencies and distinguish calculated, simulated, measured and unverified characteristics. See engineering/functional-blocks/CONTEXT.md and brain/records/DEC-018-functional-block-datasheets.md. This is a final handoff requirement; complete block datasheets are not yet delivered and no existing engineering gate is waived.

### 25 November 2026 — VAL-063 reverb rail-injection screen

Existing input and output coupling paths are screened with 36 DC cases, 12 native-value transients and 2 refinements. Independent DC/KCL checks pass; maximum refinement difference is 0.273 mV. Two 10 kΩ rail loads are selected as a correction candidate, adding 1.5 mA / 22.5 mW per rail and retaining 713.6 µA margin under the declared combined-injection allocation. The no-load C6-short fixture reaches 36.004 V total; the 10 kΩ fixture remains below 30.001 V. Ideal clamps, source-only regulators and no credited minimum IC load make this a conditional screen, not hardware qualification. Native CAD unchanged; next integrate R619/R620 and exact R601 identity, update supply/shutdown loading, then voltage clearances/plane. See engineering/whole-amp/reverb-600/input-clamps/review.md. All six scopes remain incomplete.

### Reuse, future plugin and scope restraint (FB-129–132)

Block datasheets also support future interface-adapter blocks. DEC-019 records a future free DSP/VST amplifier model for recording and promotion, after hardware completion. CircuitCodex is an optional targeted reference with explicit DC-only model and nonphysical-layout limits. Do not broadly overhaul the current design for these ideas: preserve blocks and finish concrete defects and unmet requirements. No plugin implementation, public release or hardware qualification is claimed.

FB-133 also adds a future ICM/RAG library of CircuitCodex functional blocks indexed by operating characteristics, with source/license/evidence provenance and numerical compatibility checks. Extraction and retrieval implementation remain deferred until after current hardware work.

## 25 November 2026 — VAL-064 native reverb rail loads

R619/R62010k rail loads and exact R601 MF0207 package/rating are integrated without audio topology changes. Native/source/bond checks pass:238 components,144 nets,17 unchanged page rasters; ERC1 unchanged, ReverbDRC0/opens0 under existing rules,138 prior drills and411 tracks preserved with four new0.8mm PTHs. Updated72-case supply screen plus4refinements retains44 engineering-flagged cases;32 loaded candidate brownouts plus refinement retain0.38320ms conditional timing reserve and150.324mV healthy-enable margin. Exact Chinese resistor identity verified, stock/Shanghai checkout remain open. See engineering/whole-amp/reverb-600/rail-load-integration/review.md and brain/records/VAL-064-reverb-rail-load-integration.md. Next voltage-domain spacing/connectors before plane, then remaining integration/routing and populated three-board fit. All six scopes remain incomplete; no fabrication release.

## 25 November 2026 — VAL-065 voltage-spacing acceptance

Current JR1/JR5 procurement requirements are corrected from low-voltage-only to tube-derived interfaces. Retained conditional faults reach293.455/276.844V, above the250V XH candidate; K3 fault-time switching is held because its open wet contact reaches138.422V versus125V DC maximum switching. No native change. Existing0.25mm rule passes, but temporary2.5mm clearance/4mm creepage comparison returns72/22reports,0opens; these are provisional constraints, not94 independent certified defects. Native header gaps0.84mm and K3 pad gap3.28mm independently checked. Source/report hashes, retained electrical topology and four negative controls pass; scoped ICM clean. Phoenix7.62mm pair is only a research lead, with stock/Shanghai delivery and exact footprint qualification open. See engineering/whole-amp/reverb-600/voltage-spacing/review.md and brain/records/VAL-065-reverb-voltage-spacing.md. Next integrate approved common buffered loop/protection and recompute exposures before committing to larger connectors, then domain rules/planes and populated three-board fit. All six scopes remain incomplete; no fabrication release.

## 25 November 2026 — VAL-066 common-buffer overload headroom

Completed 24 base comparisons, three half-timestep refinements and two power probes. Four initial wall-time limits resolved at 300 seconds with unchanged decks and numerics. The assumed transformer/tube model reaches 25.713 W at 6.602% THD with 4.276 V peak internal SEND; this is not a clean-power or hardware rating. A 12 V ceiling preserves that point but 14 of 16 overload comparisons fail the declared preservation screen. Retain higher overload headroom and evaluate a discrete return gain/follower from existing B+, preserving DEC-016's common buffered path. Independent harmonic/source audit, negative controls and scoped ICM pass. No native circuit or part adoption. Exact China procurement, wet-contact protection, routing and populated three-board chassis/drill fit remain open; all six scopes remain incomplete. See engineering/whole-amp/effects-loop/common-buffer/review.md and brain/records/VAL-066-common-buffer-headroom.md.

## 25 November 2026 — VAL-067 wet-contact protection correction set

Investigated local opposing-series27V Zeners with unchanged functional blocks:1,024 DC tolerance combinations,96 AC comparisons and85 SPICE cases. Independent source/electrical checks and timestep repeat pass. Declared clamp envelope holds WET_AC near40.056V; added-capacitance gain change stays below0.01033dB. A companion R618 change is mandatory: existing250V requirement fails at expanded344.3V supply; proposed350V MF0207 package passes the400V screen. PR01 100ohm5% R616 candidate passes a conservative isolated-discharge pulse screen, with repeated-fault/contact-parasitic behavior unqualified. Exact Chinese supplier listings are indexed leads, not live stock/Shanghai checkout verification. No native change; all six scopes remain incomplete. See engineering/whole-amp/reverb-600/wet-protection/review.md and brain/records/VAL-067-wet-contact-protection.md. Next: qualify and integrate this complete local correction set, rerun voltage/relay/native checks, then continue common-loop implementation and populated three-board routing/fit.

## 25 November 2026 — VAL-068 native wet-contact correction

D603/D604 opposing-series27V clamps, pulse-rated PR01 R616100ohm/1W/5%, and350V MF0207 R618 are integrated into source, readable07c and Reverb PCB. Native240component/621pin comparison, explicit net delta/polarity negative control, refreshed bond proof and scoped ICM pass.20other native files and17page rasters preserved; ERC1unchanged, ReverbDRC0/opens0 under current rules.140prior drills and all mounts/outline unchanged; four diode holes added and two R616 holes resized to0.9mm.192-case tolerance/loading check passes. Exact China indexed MOQ1 routes are documented; live stock and Shanghai checkout remain unverified. See engineering/whole-amp/reverb-600/wet-protection-integration/review.md and VAL-068. Full voltage spacing/contact-life, power sequencing, loop/expression adoption, remaining routing and populated three-board/drill fit remain open; no fabrication release.

November25 FB-134 reinforces all-board trace-current sizing: qualify continuous/RMS and fault currents against copper thickness, heating, voltage drop, pad necks/vias and shared returns before release. Generic widths and clearance DRC do not prove this. Current-path budget remains next work alongside voltage-spacing and populated fit.

## November25 — trace-width research

DEC-020 records the supplied articles and separates finished electrical width margin from fabrication compensation. Power/return routes target1.5× the qualified minimum finished width, preferably2× where compatible with spacing/parasitics. Provisional20% narrowing implies1.875×/2.5× drawn widths. These are engineering targets, not verified current ratings. No blanket widening or native change in this research step. Next: per-path current/stackup budgets and qualified width/neck/via rules; all-board ampacity and populated fit remain open.

## November25 current-budget and research handoff

VAL-069 replaces the auxiliary working audio allocation50mA with70mA per rail, adding R619/R620 separately; this is a conditional ideal-output/passive-load screen, not hot/fault or tank-drive qualification.12 model corners and72 supply cases/four refinements are checked;42 supply cases retain flags. Native blocks, routing and chassis are unchanged. DEC-020 includes the five additional trace references and explicit correction of unsupported audio-impedance/width/heat claims. FB-137 requires coordinated120/220V fuses; FB-138 requires actual low-level tank impedance and bounded operating-drive evidence. FB-139 records no existing USB interface/scope and a preference for affordable Mac-connected China-sourceable equipment. UMC202HD is only a candidate; protected fixture, calibrated impedance range, genuine exact-model seller and final price remain open. Continue component/current/fit work; no fabrication release or complete drill-access claim.

November25 FB-141: every component requires the applicable operating/stress rating and correct physical package before release. For resistors and dissipative semiconductors, document normal and worst-case power, hot-enclosure derating, pulse/startup/fault conditions and thermal implementation. For capacitors use voltage, ripple/loss and temperature; for magnetics use VA/current/frequency/temperature as applicable. Do not assign packages from value alone or label missing stress evidence qualified. Carry exact dimensions, maximum leads and assembly clearance into PCB/chassis checks.

## Design-journal requirement — November26, FB-142

Keep a Luna agent assigned during active engineering to record detailed problems, alternatives, decisions and verification for a future amplifier design guide or long post series paired with the actual build. Resume through docs/design-journal/HANDOFF.md; coordinator reviews technical claims. Canonical requirements and evidence remain in their existing modules. Distinguish calculations, proposed changes, native adoption and physical measurements; do not invent build results. DEC-021 owns the workflow.

## November 26 — power packaging and mathematical history (VAL-077)

Four independent five-pass reviews completed for capacitor fit, bottom power enclosure, Alien Method alternatives and combined synthesis. Conditional first comparison: lower bulk/screen power, upper local stage filters and initially upper output transformer. No native change or verified fit. Exact parts/common geometry, heater/bias/control seam, two-module PE/discharge, tank pickup/acoustics, structure and tool access remain open. Six balanced cards and two conditional protocol slots establish a plan, not experimental success. Source/card hashes and reproducible arithmetic retained;16 nominal/hypothetical calculations plus capacitor package/array geometry are linked to step-by-step Luna mathematics under DEC-022/FB-148. Historical math backfill remains queued. See [VAL-077](brain/records/VAL-077-power-packaging-review.md) and [combined plan](plans/power-packaging-synthesis/final.html). Next: source-bounded allocation/common populated geometry and current electrical interface faults; no fabrication release.

November 26 document checkpoint (FB-149–151): [Current engineering reader](docs/engineering-reader/index.html) provides HTML reports, local KaTeX and vocabulary keys. [Calculation history](docs/design-journal/calculations/current-power-packaging.html) links inputs, equations and choices. Legacy history remains retained. The complete assembly is not proved to fit or operate; exact parts, heater-reference corrections, routing and populated fit remain build holds. No automatic additional review cycle.


November 26 FB-173: user requires conductor sizing from the thinnest finished copper and current along every path. Retain the engineering 1.5× finished-width target for power/returns; the user asked about 50%, not approved a universal current multiplier. Budget physical branches and shared returns, RMS heating, peak/drop, startup and protected faults; check foil, plated barrels, pad necks and relief spokes separately. See [calculation and vocabulary](engineering/whole-amp/pcb-measured-r/current-budget/supply-copper-review.html#minimum-copper-margin). Minimum finished construction remains supplier-unconfirmed; no all-board acceptance.


November27 FB-175: use aircraft-mechanic English throughout the engineering-process guide and journal. Follow the [writing standard](docs/engineering-reader/document-standard.html): short direct sentences, one action per procedure step, consistent part names, defined terms, and explicit check/result/failed-check action. Keep equations, units and evidence limits. Review new and revised HTML chapters before delivery; untouched historical coverage remains pending.
