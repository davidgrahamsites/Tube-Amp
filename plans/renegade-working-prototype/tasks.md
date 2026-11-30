# Remaining work — one working selectable-mains prototype

Owner: Renegade integration (Codex); physical measurements and build tests belong to the builder. Updated 2026-11-24, authority FB-103. This is the execution queue beneath [plan.md](plan.md), not a new product specification. Requirements remain in the [handoff](../../Renegade_Codex_Handoff.md).

## Execution contract

One numbered task is active at a time. Complete its evidence and update this queue before advancing. If a task needs an unavailable measurement, record the exact blocked dependency and advance to the earliest independent task; never count a provisional result as a pass. Work within each functional block and its declared interfaces. An engineering change that alters another block's interface reopens the affected earlier checks.

Existing decisions stay fixed: selectable 120 V / 220 V electric build (FB-106; prior deferral superseded), four 12AX7 plus two EL34 tubes, delivered cabinet and tank, original tube input without added buffer, separate audio/power/reverb physical-board direction with control functions retained, PCB-side connectors and insulated wiring, independently removable rear wood, accessible mounting screws. Tube visibility is desirable only if function, insulation, heat and service access allow it. No purchase or manufacturing release is implied.

Effort below describes scope, not a promised elapsed time: S = bounded audit/repair; M = several linked checks; L = substantial design iteration; H = requires physical work. Each row names its inputs, output, dependencies and objective completion evidence. Exact execution revisions and commands belong in the linked module's evidence, not duplicated here.

CB-180 · The Main trial fits 180 of 191 board parts by origin. Eleven still need space. The active Main keeps its 326 copper items and 116 unwired connections. [Test a full Main placement with the 47 µF feedback package](../../engineering/whole-amp/three-board-layout/layout.html#cb180).

CB-179 · Either shutdown wire can break and the other path still switches off the modeled 12 V bus. With both wires open, the bus recovers to 11.95 V at high line. [Separate the U4 shutdown wires](../../engineering/whole-amp/three-board-layout/layout.html#cb179).

CB-178 · Two separately timed detectors shut down the modeled U4 after a short disables either timing channel. A break in their shared shutdown wire still leaves U4 energized. [Give each U4 fault detector its own timer](../../engineering/whole-amp/three-board-layout/layout.html#cb178).

CB-177 · The Power and Control drawing now matches 58 of 128 board parts. The discharge diode connects the 5 V output to the 12 V bus. A local short at the regulator input can leave this diode off. [Capture the 5 V regulator and check its discharge path](../../engineering/whole-amp/three-board-layout/layout.html#cb177).

CB-176 · C301 and C311 now sit beside U1. The reverb switch trace clears the −15 V supply. All 175 pre-existing pad groups and the four auxiliary connections remain intact. Low input capacitance can still cause extra switch transitions. [Switch filter returns beside U1](../../engineering/whole-amp/three-board-layout/layout.html#cb176).

CB-175 · The editable Power and Control schematic now covers 48 of 128 board footprints. All 129 represented pin numbers match the board across 35 nets. Ordinary KiCad electrical checks report zero findings. [Power and Control working schematic](../../engineering/whole-amp/three-board-layout/layout.html#cb175).

CB-174 · Power and Control now has 85 open connections, down from 89. The −15 V output reaches JC003, U7 has a board ground return, and both regulator feed branches have new copper. [Four auxiliary supply connections on Power and Control](../../engineering/whole-amp/three-board-layout/layout.html#cb174).

CB-173 · The largest local-return pulse was 0.646069 V against the 0.700 V quiet limit. The remote connector return reached 1.05919 V in a matched fault test. Keep the two return resistors and filter ground together during Main placement. [Keep the mixer return at the filter ground landing](../../engineering/whole-amp/three-board-layout/layout.html#cb173).

CB-172 · The board now has four two-pin JST headers for the pedal and panel switches. All 179 existing pad groups survived the change. The closest plug is 1.89 mm from the rectifier courtyard. Hot service clearance and switch noise remain open. [Fit the four switch connectors on Power and Control](../../engineering/whole-amp/three-board-layout/layout.html#cb172).

CB-171 · The original U4 current limit starts the modeled board load at the current low-line bank voltage. A separate cutoff holds U4 off after sustained shorts. Repeated brief shorts and a failed sense path still need independent thermal protection. [Test U4 with its board loads and a separate undervoltage cutoff](../../engineering/whole-amp/three-board-layout/layout.html#cb171).

CB-170 · The Main schematic now carries the two 500 V mica packages. All 6,932 receiver frequency sweeps and 96 loaded tones passed at the 5% C928 grade. The closest tone has 0.00278 dB of margin. Their final board positions remain open. [Assign the two mica filter packages and check receiver gain](../../engineering/whole-amp/three-board-layout/layout.html#cb170).

CB-169 · All eight 12 V pads on Power and Control now connect. Its open count fell from 94 to 89. The trial U4 current limit reduces short power but stalls with one startup load and misses the low-line input target by 2.6 mV. [Connect the 12 V bypass and test regulator shorts](../../engineering/whole-amp/three-board-layout/layout.html#cb169).

CB-168 · All 256 charged-bank cases passed with the modeled 4 nH shared return. A separate hot bank-B test failed at 5 and 6 nH. The maximum charger current raises the failed ceramic arm’s 50 ms resistor power to 0.1154 W. [Locate the mute fault in the shared return](../../engineering/whole-amp/three-board-layout/layout.html#cb168).

CB-167 · The selected 0.20 Ω bulk and ceramic branches restore the quiet-mute margin in the targeted mica capacitor tests. A short across the bulk capacitor bypasses its damping resistor and reaches 41.2 A in the assumed 50 mΩ fault path. [Test the selected damping resistors at three bank short locations](../../engineering/whole-amp/three-board-layout/layout.html#cb167).

CB-166 · The effects-return mute exceeds 0.700 V when the fault simulation resolves a shorter time interval. Both mica grades remain trial parts. The Main routing from CB-165 is retained. [Repeat the quiet mute fault with finer time steps](../../engineering/whole-amp/three-board-layout/layout.html#cb166).

CB-165 · Main now has 116 open connections, down from 129. Thirteen new paths join the preamp signal and ground pads. Power and Control has 94 opens and Reverb has zero. [Route the downstream clean and drive preamps on Main](../../engineering/whole-amp/three-board-layout/layout.html#cb165).

CB-164 · Two 500 V mica capacitor packages cleared the isolated Main-board spacing check. Both tolerance options passed 96 mute faults in total. The narrowest quiet margin was 1.39 mV. Both parts remain trial parts. [Check the two effects-return filter capacitors](../../engineering/whole-amp/three-board-layout/layout.html#cb164).

CB-163 · Both footswitch inputs and both panel buttons now reach their filters on Power and Control. The native board has 94 open connections, down from 116. [Connect the channel and reverb footswitch inputs and panel buttons](../../engineering/whole-amp/three-board-layout/layout.html#cb163).

CB-162 · The film-capacitor trial passes the hot audio checks with 1% resistors. Both PA340 inputs still exceed their supply during sudden rail loss. [Check the return clamps, gain capacitor and feedback resistor heat](../../engineering/whole-amp/three-board-layout/layout.html#cb162).

CB-161 · Power and Control has 116 open connections. The two relay flyback diodes now reach the 12 V harness landing, both drivers reach regulator ground, and the reverb filter reaches the logic input resistor. [Connect the relay supply, driver ground and reverb pushbutton filter](../../engineering/whole-amp/three-board-layout/layout.html#cb161).

CB-160 · Power and Control now has 122 open connections, down from 133. Both relay drivers connect to their gate resistors, connector pins and flyback diodes. The shared supply and ground still need copper. [Route the channel and reverb relay drivers](../../engineering/whole-amp/three-board-layout/layout.html#cb160).

CB-159 · The split feedback leg cuts stored energy and differential stress. A direct rail fault still puts both PA inputs above their supply. The open-feed model now uses the four 47 µF capacitors on Main. [Check both PA inputs during rail loss and correct the cutoff reservoir model](../../engineering/whole-amp/three-board-layout/layout.html#cb159).

CB-158 · Five Main parts failed spacing inside their original footprints. The new 470 kΩ R922 assignment clears the rail rule. The two capacitor candidates clear the dry-output spacing in trial patterns. [Check spacing inside the unplaced Main components](../../engineering/whole-amp/three-board-layout/layout.html#cb158).

CB-157 · Power and Control has seven fewer open connections. R804 now feeds U5 through copper. Both reset pull-ups mount on the back through their existing holes. [Connect the logic regulator feed and clear the socket ends](../../engineering/whole-amp/three-board-layout/layout.html#cb157).

CB-156 · Main has eight fewer open connections. Both poles of the channel relay now reach their jacks and selector resistors. Main has 129 open connections, Power and Control has 140, and Reverb has zero. [Connect both poles of the Main channel relay](../../engineering/whole-amp/three-board-layout/layout.html#cb156).

CB-155 · Power and Control has 39 fewer open connections. Eleven logic nets now have complete copper paths. The hot resistor and socket extraction space still constrain placement. [Route the reset supervisor and two logic sockets](../../engineering/whole-amp/three-board-layout/layout.html#cb155).

CB-154 · The rail terminal now has its native package. Its body has no top-side site in the fixed Main layout on the tested grid. C923 is the last Main symbol awaiting a package assignment. [PA supply terminal fit on Main](../../engineering/whole-amp/three-board-layout/layout.html#cb154).

CB-153 · Ten Main parts now have checked package assignments. A 22 µF film feedback trial passes the loaded audio sweep. The unprotected PA340 inputs exceed their ratings during simulated rail collapse. [Main return capacitor and input protection](../../engineering/whole-amp/three-board-layout/layout.html#cb153).

CB-152 · Two 1.18 MΩ buffer bias resistors restore the normal-return level in all 16 nominal cases at 25 and 85 °C. One-percent upper-divider spread still takes the output outside the 6.40–6.60 V target. [Correct the normal-return gain on Main](../../engineering/whole-amp/three-board-layout/layout.html#cb152).

CB-151 · A transverse pair of stud-mounted reservoir capacitors eliminates the oversize clamp problem. The first fuse-holder arrangement projects 67.2 mm below the tray before wiring and an outer guard. The 51 mm transformer move, vent deflection, fuse coordination and speaker clearance remain prototype design checks. [Stud-mounted capacitors and fuse service space](../../engineering/whole-amp/three-board-layout/layout.html#cb151).

CB-150 · Main now carries both channel buffers and their divider resistors. All 55 earlier copper segments and vias are retained. Six relay connections still need copper. Three modeled high-impedance source cases miss the normal-return level target. [Socketed channel buffers on the Main board](../../engineering/whole-amp/three-board-layout/layout.html#cb150).

CB-149 · The revised channel mute closes on loss of the 5 V supply. A 470 Ω feed reduces the relay-motion fault pulse to 12.67 mV in simulation. A 1.46 V fault pulse remains when audio returns. Continue the fade and fault inhibit before fitting the mute. [Channel switching, loss of logic power and return of audio](../../engineering/whole-amp/three-board-layout/layout.html#cb149).

CB-148 · A two-switch U4 protection trial retains 13.053 V at low line with the reservoir fuses and a 40 mΩ carrier-contact allowance. In startup simulations the regulator reached at least 11.9877 V with either switch failed short. The service carrier, transient clamps and Main selector placement remain in development. No Fischer reprint is due. [Redundant cutoff on the removable regulator-feed carrier](../../engineering/whole-amp/three-board-layout/layout.html#cb148).

CB-147 · Two keyed reservoir connectors now have copper and matching editable schematics. A 7.8 Ω feed with four reservoir fuses gives a 13.112 V low-line floor. A direct grounded-tab mounting trial raises the U4 thermal margin to 0.646 °C. The Main send stage needs more room and a transfer mute. Keep the existing Fischer print. [Keyed Power and Control connections, reservoir fuses and U4 cooling](../../engineering/whole-amp/three-board-layout/layout.html#cb147).

CB-146 · A local electronic fuse and 4.7 Ω plus 3.9 Ω feed give U4 13.030 V at low line and 96.979 °C at the separate hot corner. The fault model limits both resistor loads. The 0.021 °C thermal margin, bank-lead protection, startup and turn-off spikes still need engineering work. Keep the existing Fischer print. [Local current cutoff and regulator temperature](../../engineering/whole-amp/three-board-layout/layout.html#cb146).

CB-145 · Two keyed plugs clear the parts in a trial layout. At 25 mΩ per external branch the 8.9 Ω feed drops below 13 V. A short at U4’s input overloads both feed resistors. The Power and Control board retains the four routed CB-144 diodes. Keep the printed Fischer guide. No cabinet or bench measurement is due from the owner. [Two keyed reservoir plugs and a short at the U4 input](../../engineering/whole-amp/three-board-layout/layout.html#cb145).

CB-144 · All four higher-surge rectifiers are on the native Power and Control board. The winding-connector trial gives 13.030 V at U4 with the proposed 8.9 Ω feed. Cold inrush reaches 88.40 A in the nearly lossless model. The reservoir connectors and feed fault protection remain open. Keep the current Fischer guide. [Four routed rectifiers, cold turn-on and diode heating](../../engineering/whole-amp/three-board-layout/layout.html#cb144).

CB-143 · A removable two-pin winding connector fits on the trial board. With the 8.9 Ω feed, the revised 144-case model reaches 13.026 V at U4 with conditioned contacts and 96.723 °C in the heat case. The connector and feed remain candidates. The five reservoir plugs still need more space. No cabinet measurements or reprint are due. [Winding plug, contact ageing and U4 feed](../../engineering/whole-amp/three-board-layout/layout.html#cb143).

CB-142 · The Power and Control board has five removable bank tabs and 179 open connections. Across three boards, 313 remain. The trial supply gives 13.185 V at U4 in the thin-copper case. A separate low-resistance case reaches 97.032 °C at U4 against its 97 °C limit. The proposed insulated plug exceeds its board allowance at all five sites. Continue the diode pin connections, plug clearance and cooling checks. Keep the existing Fischer print. [Routed bank and regulator supply](../../engineering/whole-amp/three-board-layout/layout.html#cb142).

CB-141 · The higher-surge rectifier trial peaks at 78.78 A. Its two anodes must be joined. The 8.6 Ω feed gives 13.193 V at U4 with only 0.042 °C modeled cooling margin. [Higher-surge bridge and revised feed](../../engineering/whole-amp/three-board-layout/layout.html#cb141).

CB-140 · The 100 VA transformer improves low-line voltage. Its turn-on reaches 78.18 A on the present nominal 75 A surge rectifiers and U4 reaches 98.14 °C against 97 °C. Continue with a higher-surge bridge and tighter U4 feed. Keep the existing Fischer print. [Loaded transformer, temperature and surge](../../engineering/whole-amp/three-board-layout/layout.html#cb140).

CB-139 · The two-can screw-terminal reservoir now has a wiring model and an under-tray mounting study. With the original 50 VA transformer and 5 mΩ charging paths, the original bank misses U4 by 10 mV. The stressed two-can candidate clears it by 9 mV. [Reservoir feeds and mounting study](../../engineering/whole-amp/three-board-layout/layout.html#cb139).

CB-138 · The Power and Control board now specifies 70 µm copper, wider rectifier traces and a routed 7.2 Ω U4 feed midpoint. It has 185 opens. The 3 mΩ-per-lead model meets the sampled voltage targets; resistance from the bank to the regulator and the four-can mounting remain open. Keep the existing Fischer print. [Native copper and supply checks](../../engineering/whole-amp/three-board-layout/layout.html#cb138).

CB-137 · Four ST Schottky rectifiers and both winding inputs now have six native copper connections. Power and Control has 186 opens. Copper loss brings U4 to 12.991 V against 13 V. Four 22,000 µF cans need a supported bank location. Continue the low-resistance charging path. No Fischer reprint is due. [Bridge and reservoir checks](../../engineering/whole-amp/three-board-layout/layout.html#cb137).

CB-136 · U7 now has an editable five-part schematic. All 11 pins match the routed PCB and KiCad found zero electrical-rule violations. The other 125 Power and Control footprints await integrated source. Keep the existing Fischer print. [U7 drawing and checks](../../engineering/whole-amp/three-board-layout/layout.html#cb136).

CB-135 · The large U5 sink overlaps seven footprints and a regulator reserve. The narrower option would displace five resistors. Keep the two existing sink locations and check added heat paths to the tray. No Fischer reprint is due. [Internal heatsink checks](../../engineering/whole-amp/three-board-layout/layout.html#cb135).

CB-134 · Eight U7 supply paths are routed. Power and Control has 192 open connections. The extra 20 mA per rail exposes a low U4 trough and excess U7 heat. A 7.2 Ω feed and separate U5 sink meet the simulated targets with 0.23 °C thermal margin. Verify internal fit and cooling. Keep the existing Fischer print. [Power PCB and thermal checks](../../engineering/whole-amp/three-board-layout/layout.html#cb134).

CB-133 · Separate buffered relay poles preserve normal return with send shorted. A fast startup fault still injects 3.027 V during transfer. Check a transfer mute before updating Main. [Selector checks](../../engineering/whole-amp/three-board-layout/layout.html#cb133).

CB-132 · A shorted C6 exceeded the channel relay’s 125 V DC switching limit. Two dividers ahead of K2 reduced the worst simulated contact voltage from 209.045 to 2.077 V DC. Check off-channel bleed, switching and startup before adopting this change. [Selector checks](../../engineering/whole-amp/three-board-layout/layout.html#cb132).

CB-131 · The return jack, shield grounds and ±15 V entry now have copper to U901. All 120 Main footprints match. Fifty-nine more Main parts await placement. Continue with U900, the send divider and the Power and Control supply source. No cabinet action is due. [Jacks, harness and PCB verification](../../engineering/whole-amp/three-board-layout/layout.html#cb131).

CB-130 · The seven-part U901 return stage is placed and locally routed on the stepped Main board. All 117 Main footprints match the schematic. Sixty-two Main parts await placement. Continue the pedal-send and jack harness, PA protection and supply integration. Keep the Fischer guide already printed. [Main placement and overload results](../../engineering/whole-amp/three-board-layout/layout.html#cb130).

CB-129 · Six precision feedback resistors and the optical series switch have sourced trial footprints. Twelve Main parts still need footprints. Simulated capacitive pickup on an open return cable requires a shielded return and a prototype check. Continue with native return-stage placement. [Package and jack checks](../../engineering/whole-amp/three-board-layout/layout.html#cb129).

CB-128 · The Main effects loop and PA340 recovery stage are in KiCad. All 110 placed Main footprints match the schematic. MIX_OUT reaches C19 and R24 on copper. Place the 69 remaining Main circuit parts and finish protection and harness integration. [Native circuit and board checks](../../engineering/whole-amp/three-board-layout/layout.html#cb128).

CB-127 · The Reverb connector tails gain 3.5 mm of nominal wall clearance. The two signal plugs still project over Main during insertion. Check the seated profiles and service paths while capturing the Main receiver. The routed Reverb board and Fischer gauge are unchanged. [Tray checks](../../engineering/whole-amp/three-board-layout/layout.html#cb127).

CB-126 · Reverb closes all 18 dry surface-spacing findings and keeps zero opens. The shortest modeled surface path is 4.1351 mm against 4.00 mm. The separate wet-fault screen, mated connector fit, Main capture and Power with Control routing remain open. [Three-board layout and checks](../../engineering/whole-amp/three-board-layout/layout.html#cb126).

CB-125 · The Reverb board closes all seven remaining connections. KiCad reports zero active-rule violations. A separate 4 mm surface-path comparison flags 18 locations. The mated connector and lead-to-metal envelopes, Main circuit capture and Power with Control routing remain open. [Reverb routing and connector review](../../engineering/whole-amp/three-board-layout/layout.html#cb125).

CB-124 · Reverb routing closes 91 of 98 open connections. The seven remaining links belong to the dry interface and the JR1/JR5 returns. Their legacy connectors have 0.84 mm pad clearance against a 2.50 mm functional screen. No owner measurement or Fischer reprint is due. [Reverb routing and copper plot](../../engineering/whole-amp/three-board-layout/layout.html#cb124).

FB-196 · The owner has already printed the Fischer pattern. Defer any replacement print until the geometry is final. Continue circuit and layout work.

CB-123 · Three native placement candidates now carry Main audio, combined Power and Control, and separate Reverb. FB-195 moves contact, low-line and covered-temperature measurements to prototype commissioning. The only owner check now is the empty-cabinet Fischer paper test. Routing, harness pinouts and populated fit are open. [Three-board placement](../../engineering/whole-amp/three-board-layout/layout.html).

CB-122 · T04 remains open. Both enabled relay drivers need 330 Ω feeds to keep the LM317L within its 5 V reference test condition at low line. Use the revised stimulus files for the contact fixture. Physical contact and covered-temperature checks remain open. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb122).

CB-121 · T04 remains open. Use each AQV209G contact directly in the isolated 9 V loop; an open MAIN hides a BYPASS pulse in the assembled circuit. Sixteen simulated LED pulse shapes are ready for comparison with the delivered stimulus. Physical contacts remain unmeasured. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb121).

CB-120 · T04 remains open. Keep the audio network and PA fit pattern. Select the passive 10 kΩ relay-input bleed for the isolated contact test. The 3 ms late-short pulse is gone; at 1 ms the real contact response is unknown. A 7.4 Ω U4 feed meets the modeled voltage and thermal targets. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb120).

CB-119 · T04 remains open. A separate return switch fixes the cold-start pulse in simulation, but a welded switch subjects its gate to −24.07 V against a ±12 V rating. Keep layout on hold. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb119).

CB-118 · T04 remains open. A base clamp blocks 32 late commands in simulation. A forced-high command during startup still produces 7.685 mA. The revised 19.1 Ω feed restores U5 headroom. Covered cooling and contact timing remain open. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb118).

CB-117 · T04 remains open. Opening the raw relay feed stops sustained current, but a false command 3 ms after logic collapse still draws an 11.4 mA pulse from the input capacitors. Inhibit the low-side drivers directly. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb117).

CB-116 · T04 remains open. The held-rail supervisor clears the modeled permits on sustained sag and power cycling. TI model timing at 70 °C contradicts its reference-load specification. Covered fit, hot reset and driver inhibition during logic power loss need hardware evidence. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb116).

CB-115 · T04 remains open. The revised cooling fixture targets 96.77 °C at U4 and 96.82 °C at U7 at 70 °C inlet. Both sink performance and tab joints require measurement with the cover installed. Cabinet fit and cutoff bench timing remain open. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb115).

CB-114 · T04 remains open. Either working fault input holds both PA permits off after a 12 V short clears in simulation. Gate readiness at the flip-flop data input. A gated ARM clock restarts with the button held. Hot contacts, mixer response and power-on reset still need fixture evidence. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb114).

CB-113 · T04 remains open. The extra veto load passes 36 source cases and 72 regulator checks. U4 retains 86 mV of input margin and reaches 98.78 °C in the covered-sink model. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb113).

CB-112 · T04 remains open. A 12 V loss now has a separate cutoff-LED power switch candidate. With 100 nF at each driver the modeled LED current falls below 10 µA within 0.925 ms of the rail threshold. Recovery still needs a cleared RUN latch. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb112).

CB-111 · T04 remains open. The 12 V regulator can exceed 132 °C under a sustained high-line short. A raw-powered latched temperature monitor is a fixture candidate. Forced shutdown passes 36 controls. The actual hotspot, latch and PA mute response remain open. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb111).

CB-110 · T04 remains open. U4 pin 1 now has a 1.80 kΩ candidate current limit. All 48 short transients finished. The loaded high-line short still dissipates 9.61 W and requires a sustained-fault check. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb110).

CB-109 · T04 remains open. The SK 624 75 and SK 426 75 auxiliary pair clears the proposed 130 mm tray in the drawing, with 4.928 mm left at U4 before clamps, leads and tolerances. The earlier rear-board volume conflicts. Covered cooling, cabinet fit and actual cutoff timing remain open. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb109).

CB-108 · T04 remains open. U4 reaches 107.925 °C when 70 °C air coincides with the restricted shared sink. A dedicated U4 sink and a separate U5/U6/U7 sink reach 98.833 and 98.545 °C at their hottest devices under the new installed targets. Both bare sinks cannot share the proposed end wall. Covered thermal measurements, cabinet fit and cutoff timing remain open. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb108).

CB-107 · T04 remains open. With pass and guard failed through, opening the precharge bypass leaves 29.612 mA at 10 ms if the main disconnect is welded. At 550 V the unloaded PA crosses 350 V at 74.087 ms. The 9 V fixture distinguishes main isolation from precharge conduction before the hot cutoff test. Cabinet fit and covered heat also remain open. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb107).

CB-106 · T04 remains open. A welded feed with early source loss duplicates a genuine 2.001 ms opening. After source recovery the welded path reaches 353.190 V. The revised scope reader requires a sustained drive and settled current for a timing pass. Cabinet fit, covered heat and bench cutoff evidence remain open. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb106).

CB-105 · T04 remains open. Two 470 Ω feed resistors and the revised raw filter hold the worst modeled PA peak to 348.926 V. A 5 ms residual-current tail still misses the 10 ms interruption deadline after 8 or 10 ms at full feed. The scope reader distinguishes both failures. Cabinet fit, covered heat and real cutoff waveforms remain open before layout. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb105).

CB-097 · T04 remains open. With an added 8 mA monitor load, 7.5 Ω restores U4 input to at least 13.106 V and holds modeled junction temperature below 97.97 °C. Two independent references veto 550 V after a single reference fault. With 100 µA backfeed and one bleed open, rearm takes up to 46.55 s. Covered cooling, interrupted-current timing and the Fischer cabinet fit still need physical evidence. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb097).

CB-092 · T04 remains open. The 6.8 kΩ precharger reaches 300 V within 3.904 s with the modeled sensing load. The filtered bypass witness rejects all 48 fixed-position rail steps. The loaded PA rail stays at 309.00–310.59 V. The raw window vetoes 550 V in all eight tested single-resistor fault classes. Divider stress, a shared reference fault, physical interruption, covered cooling and cabinet fit remain open. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb092).

CB-082 · T04 remains open. The independent PA cutoff candidate now limits the modeled 550 V guard-bypass fault with 10 ms delay to 349.247 V. Startup reaches 300 V in 3.936 s. The four-film reservoir doubles stored energy. Physical timing, pin overshoot, pulse stress, cooling and cabinet fit remain open. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb082).

CB-079 · T04 remains open. Finite PLAY banks pass 24 loaded tone cases. All 128 feedback-capacitance cases meet the gain limit. Cabinet fit, measured bias impedance, mute timing and covered heat remain open before three-board layout. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb079).

CB-077 · T04 remains open. The 38.200 kΩ setting passes 7,004 gain sweeps and 96 loaded tones. Added damping passes 64 quiet shorts and 128 regulator faults. The exact bulk resistor passes a bounded single-pulse comparison. Physical cabinet fit, covered heat and actual bias impedance remain open. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb077).

CB-063 · T04 remains open. The alternative 400 V windings narrow the simulated gain span. The 3.9/8.2 mH pair misses the quiet-mute limit by 1.331 mV. The 120 pF trial, PA cooling and rear-cover fit remain under test. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb063).

CB-050 · T04 remains open. The revised filter passes 30 loaded signal and mute cases. Giving U5 its own sink lowers the worst modeled U4 junction to 97.49 °C. Independent component spreads, assembled temperatures and rear-cover fit remain open. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb050).

CB-042 · T04 remains open. Four reservoir cans pass the imposed cold supply cases with only 4.4 mV negative margin. All 32 finite-bank faults pass. Four quiet pulses exceed 0.70 V and three 20 kHz cases exceed 1% distortion. Changing the bridge bias resistors does not clear the limit. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb042).

CB-038 · T04 remains open. The integrated LT1763/SiC model finishes all 32 regulator fault cases below 1 V at the mixer. Cold auxiliary troughs, the regulated charger, real isolation and covered fit remain open. [Electrical checks](../../engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb037).

CB-031 · T04 remains open. Qualify the actual reverse-blocked charger and detector timing, cold rail trough and covered cabinet fit. [Cold margin](../../engineering/whole-amp/effects-loop/common-buffer/shunt-device.html#cb030) · [Charge and dropout timing](../../engineering/whole-amp/effects-loop/common-buffer/shunt-device.html#cb031).

CB-029 · T04 stays open. Increase the cold finite-reserve margin, qualify charging and cold ripple, and check covered temperature and rear clearance. [Reserve threshold and charger limits](../../engineering/whole-amp/effects-loop/common-buffer/shunt-device.html#cb028).

CB-020–026 · T04 stays open. A 4.7 MΩ bleed and 560 pF mixer capacitor pass the preliminary audio and post-note screen together. Check hot charger input, loaded-bias cutoff and installed cabinet fit before three-board placement. [Mute, charger and reserve](../../engineering/whole-amp/effects-loop/common-buffer/shunt-device.html#cb025).

CB-019 · T04 stays open. The modeled bank carries a disconnected charger through the 3.01 ms handover. Resolve a direct short across the bridge bias, actual charger and return-path inductance. [Finite hold-up test](../../engineering/whole-amp/effects-loop/common-buffer/shunt-device.html#cb019).

CB-018 · T04 stays open. The bridge passes the loaded audio and burst tests with a held bias source. Qualify its charger and hold-up through handover, diode charge, installed thermal path and cabinet fit. [Bridge fault comparison](../../engineering/whole-amp/effects-loop/common-buffer/shunt-device.html#cb018).

CB-015 · T04 stays open. CB-014 passes the revised gain and selected-pair mute screens. The unmodified shunt distorts intermediate signals. One-way bias corrects the 12 audio tests but fails gate injection. [Device and floating-driver report](../../engineering/whole-amp/effects-loop/common-buffer/shunt-device.html).

CB-013 · T04 remains open. Test the floating SiC driver and matched-pair spread after the silicon source-bias failure. Use the installed cover and paper kit before placement. [CB-012/013 shunt comparison](../../engineering/whole-amp/effects-loop/common-buffer/shunt-device.html).

CB-011 · T04 stays open. Bench-check low-level shunt capacitance, fault cutoff and installed temperatures. Use the five-page paper kit for the rear cover before placement. [CB-010/011 evidence](../../engineering/whole-amp/effects-loop/common-buffer/gain-cutoff-template.html).

CB-009 tested the revised return at low line and checked winding voltage, regulator losses and the guarded PA sink against the approximate 155 mm cabinet reading. T04 remains open for full-load audio, faults, fit and thermal verification. [Qualification report](../../engineering/whole-amp/effects-loop/common-buffer/winding-rail-fit.html).

CB-008 checked sudden-loss protection, a 50 VA auxiliary transformer and external cooling. T04 awaits installed transient, full-band and fit checks. [Qualification report](../../engineering/whole-amp/effects-loop/common-buffer/sudden-loss.html).

CB-007 screened the dedicated PA340CC supply, independent cutoff, two mute circuits and installed cooling budgets. T04 remains active. Resolve auxiliary winding capacity, abrupt rail-loss timing, raw maximum and case-temperature proof before routing. [Fault results and part limits](../../engineering/whole-amp/effects-loop/common-buffer/supply-cutoff.html).

CB-006 tested a return-stage candidate against the CB-005 load. Verify the dedicated rail, independent trip, startup mute, removable carrier and heat path before native layout. [Signal and fault results](../../engineering/whole-amp/effects-loop/common-buffer/apex-return.html). T04 remains active.

## Ordered queue

| Task | Status / depends on | Work, owner and edit surface | Done evidence | Effort |
|---|---|---|---|---|
| T01 — Establish the current baseline | DONE, 2026-11-24 | Integration: compare active board hashes with the last native receipts; separate resolved faults from current gates. Inputs: commit `1c5e8c7`, current CAD and last local-loop receipts. | All four hashes match; 234 unconnected items, 68 missing courtyards, 182 stale symbol paths. Original two full-window simulation timeouts resolved; RETURN experiment still fails both 20 kHz cases. This is baseline verification, not a new DRC run. | S |
| T02 — Repair schematic/PCB identity | DONE, 2026-11-24; T01 | PCB integration: reconcile current native symbol paths on all four boards. Preserve every non-path byte, circuit, placement, copper, drills and settings. Output: path-only patch and native audit in `pcb-measured-r/review/`. | Native reload succeeds, all intended references have current paths, no duplicates, zero pad-contract errors; evidence proves no geometry/electrical edits. Full-project automatic update remains held until T03/T13. | S |
| T03 — Define earth and signal-ground connections | DONE at logical-contract level; physical gates T09/T12/T17; T02 | Electrical: reconcile native GND/PE grouping with circuit contract, chassis bonding, shields, supply returns and interboard harness. Output: one explicit bond/return diagram and consistent native/contract nets. | Manufacturer/applicable electrical evidence supports topology; protective earth remains intact; endpoint-group parity passes; competent physical review remains a release gate. | M |
| T04 — Qualify the amplifier and loop envelope | ACTIVE; T03 | Simulation: correct/qualify output-transformer and load model; sweep relevant channel/control settings, supply/load corners, clean operation and overload. Input: original topology and effects-loop fixtures. | Stable physically defensible model, explicit assumptions, clean-output/clip behavior, measured-node limits and separate clean/overload requirements for SEND/RETURN. Extreme clipped peaks do not silently become the clean specification. | L |
| T05 — Finish the effects SEND/RETURN | Queued; T04 | Electrical: compare costed recovery candidates at the existing interface; qualify loading, dry/wet/spring-drive transfer, protection, hot-plug, startup, clipping and recovery. Adopt only the successful candidate in readable CAD. | Full acceptance matrix including 20 kHz completes with justified numerical limits; both simulation failures explained or replaced by a qualified model/topology; exact parts, supply demand and revised interfaces recorded. No silent extra tube or loop relocation. | L |
| T06 — Close power and switching faults | Queued; T05 | Electrical: finish HV/heater/bias/control/reverb load budget, local filters/bypass, supervisor-release and relay-gate corners, R40 pulse stress, suppression and power sequencing. Review optical isolation against actual benefit; mechanical relays remain baseline unless change justified. | Rated parts at worst operating conditions; startup/shutdown, brownout, relay reset/debounce and switch-noise tests; supplies cover adopted loop demand. | L |
| T07 — Finish spring reverb and expression control | Queued; T06 | Electrical: qualify received tank's AC load and safe drive; complete wet-only expression interface and protection. Existing measured DCR is not AC impedance or a safe-current rating. | Heel=dry, toe=knob setting, unplugged=normal; dry unchanged; tank-drive/recovery limits, faults and pedal wiring verified in models and a specified bench procedure. Missing physical tank data remains explicit. | L/H |
| T08 — Finish exact parts and China sourcing | Queued; T04–T07 | Components: select PT/OT, tubes/sockets/retainers, speaker, pots/knobs, remaining passives/semiconductors and hardware; confirm quantity-one China availability and delivered cost. | Complete BOM with exact MPN/drawing revision, ratings, pin maps, footprint and envelope evidence; approved substitutes controlled. Speaker fits the measured 270 mm aperture and actual bolt/depth constraints or an owner-reviewed alternative is presented. | L |
| T09 — Finish harnesses, connectors and holes | Queued; T08 | Harness/PCB: select headers, mates, contacts, insulated wire/crimp tools, shield terminations, fuses/earth hardware, strain relief and cable ties. Define interboard interface pinouts. | No bare leads soldered directly to PCB for field wiring; voltage/current/pitch/crimp/insulation verified. Every round hole or plated slot checked against maximum lead geometry and finished-hole tolerance; connector mating/removal envelopes included. | L |
| T10 — Lay out the populated three-board chassis | Queued; T08/T09 | Physical: allocate control circuitry without losing its functional block; fit all parts, six tubes, speaker, tank, metal shields and wiring. Mount metalwork to fixed structure. | Dimensioned shared assembly shows no collisions, independent back removal, tube/connector service paths, airflow, cable bends and chassis extraction. Board outlines derive from the populated assembly. Optional tube sightline checked here. | L/H |
| T11 — Prove screw and drill access | Queued; T10 + actual tool envelope | Physical: place flanges/fasteners with chuck, body, bit and approach/withdrawal space. Prepare full-size templates and assembly sequence. | Every required screw reachable in its real assembly state; user checks 1:1 templates in actual cabinet. Tool dimensions and ambiguous cabinet-depth datum confirmed. Nominal screwdriver access is insufficient. | M/H |
| T12 — Set electrical PCB constraints | Queued; T06/T09/T10 | PCB/electrical: derive trace/via capacity, temperature rise, voltage drop, insulation spacing, thermal keepouts, grounding/return planes and EMI/RFI placement rules. | Each net class has evidence-backed limits for actual voltage/current/copper/stackup/environment. High-current/noisy returns separated from sensitive paths; no arbitrary universal clearance or ground fill used as proof. | M |
| T13 — Complete readable schematics and native parity | Queued; T05–T12 | Schematic: finish all changes using Schematic Humanizer; show signal flow and local loops with explicit block interfaces and useful connector/test labels. | Every sheet visually reviewed at readable scale, ERC reviewed, source/native endpoint and value parity verified, all pin/power/footprint mappings checked. Native schematic-to-board update tested on copies, scoped to each board. | L |
| T14 — Finish PCB placement and routing | Queued; T10–T13 | PCB: implement three physical boards, preserve blocks, local bypass/relay/grid-stopper placement and service keepouts; replace 68 provisional wire ports; complete all connections with suitable widths and corner geometry. | Zero unexplained unconnected items; source-backed courtyards/drills; planes/returns and layer transitions inspected. Recheck electrical and populated mechanical interfaces after any placement change. | L |
| T15 — Run final design and fabrication checks | Queued; T14 | Integration: strict ERC/DRC, complete requirements matrix, current/insulation audit, drill/slot/CAM review, populated fit, tolerance stack, thermal/noise plan and clear assembly drawings. | Same-revision checks and visual reviews pass with no hidden rule suppression; boards, chassis, panel, harness and BOM agree. Fabrication hold removed only for packages whose gates actually pass. | L/H |
| T16 — Prepare quantity-one release and cost decision | Queued; T15 | Integration + owner: assemble Gerbers/drills, PCB fab notes, dimensioned metalwork/panel drawings, harness/crimp schedule, BOM, quotes and build/test instructions. | Owner receives concrete total cost, limits and release files to approve manufacture/purchases; version manifest and archived receipts. No supplier contact/order assumed. | M |
| T17 — Inspect parts and build unpowered | Physical; T16 | Builder + reviewer: inspect received parts, lead/slot fit, crimp pull/continuity, wiring, protective earth, insulation, clearances, tube retention and full dry assembly. | Recorded physical inspection, screw/back access, discharge and pre-power checks; defects corrected against as-built revision. | H |
| T18 — Commission and accept the complete amp | Physical; T17 | Competent builder/reviewer: staged powered tests, then both channels, loop, spring/expression and switching in the cabinet. | Measured supply/stress/output/noise/stability, thermal soak, hum/rattle, controls and service acceptance; corrected failures retested; as-built schematic/BOM/firmware if any and costs delivered. | H |

P03–P05 of the parent plan map to T03–T15. Early component and packaging evidence may be read during electrical tasks; T08/T10 are closure gates, not a prohibition on necessary earlier research. Any scope/cost choice is presented before adopting it. Routine engineering fixes proceed under existing authority.

## Owner decisions and missing inputs

| Item | When needed | Current approach |
|---|---|---|
| Economical quality / spending policy | ANSWERED 2026-11-24 (FB-104); exact quote approval at T16 | Keep cost low without sacrificing quality; avoid hi-fi/boutique premiums. No numeric ceiling supplied or needed to continue. [Provisional estimate](../../engineering/component-selection/evidence/prototype-cost-allowance-2026-11-24.md): ¥3,150–5,900 remaining including the provisional dual-voltage allowance; engineering baseline target around ¥4,000, not owner-approved expenditure. |
| Effects-loop tradeoff if preserving original behavior adds substantial circuitry/cost | After T04/T05 produces concrete, tested, costed alternatives | Keep required loop and current insertion point; no silent feature reduction or bootstrap adoption. Present recommendation, sound/behavior change, cost and fit impact together. |
| Speaker sound/cost preference or cabinet modification | T08 only if competing suitable candidates or unavoidable conflict remain | Prefer a part that fits the existing cabinet. Current 283 mm-cutout reference does not fit a 270 mm aperture; no cutting approved. |
| Final control positions, labels and panel finish | After T10/T11 full-scale proof, before T16 | Existing top/front authorization stands. Present usable full-scale layout rather than asking abstract orientation again. |
| Manufacture/purchase total and release | T16 | Approval must be for actual checked files and quote, not a general promise of readiness. |
| Actual drill/driver make/model or chuck/body/bit-tip-to-back dimensions | T11 | User deferred until available; not a design decision. No new measurement guessed. |
| Installed cabinet depth datum, speaker/tank mounting geometry, plug bends and physical template fit | T10/T11 | Request only unresolved dimensions with clear back-on/back-off instructions when exact mating geometry is ready. Existing opening 307–308 × ~53 mm was measured back ON; inside height 383 mm with rear panel OFF. |
| Existing expression-pedal identity and available bench tools/reviewer | T07/T17 | Check existing records before asking. If no pedal is owned, provide a sourced compatible option; a bench procedure is not a measured test. |

## Checkpoint

Baseline T01 completed against active file hashes on 2026-11-24. T02 completed: 182 links repaired, native reload and independent pad/path audit passed; every non-path byte matches the prior committed boards. [Evidence](../../engineering/whole-amp/pcb-measured-r/review/symbol-path-reconciliation.md). T03 logical/native contract completed: explicit GB1, native cut-wire negative control and pin/PCB mapping checks pass; no active CAD topology changed. Physical bonding remains held for T09/T12/T17. T04 is active. Historical reports retain their dated results; the newest accepted evidence determines current status. No board, chassis or panel is released for fabrication.

## Scope additions, November 24

FB-106 / [DEC-015](../../brain/records/DEC-015-switchable-mains.md): T04–T06 must cover both mains ranges/frequencies and all supply branches; T08 selects suitable primary taps, selector and fuse arrangements; T09–T13 integrate mains harness, protected selector position, markings, insulation and native schematic; T15–T18 qualify both modes. Existing 220 V schematic filenames remain baseline identifiers until verified revision.

FB-107 [panel reference](../../engineering/whole-amp/mechanical/evidence/gold-panel-reference.md): T10 compares warm-gold fine diamond-textured panel finishes, T11 proves smooth label/fastener lands and added layer/thread fit, and T16 prices the chosen material/finish. Keep the structural chassis economical. No new dimensional claim from the image.

FB-108 adds [TIG-bead heat-colour appearance](../../engineering/whole-amp/mechanical/evidence/tig-panel-reference.md) as a second panel concept, not a final replacement choice. Compare samples/cost and preserve smooth control and label areas. Output power is not rated yet: original 1650F reference is 25 W; asked whether to target approximately 25 W or investigate a larger 40–50 W design. T04/T08 must resolve this before magnetics/speaker freeze.

FB-109 closes the power-target choice: aim for approximately 25 W to keep cost and size down. T04 must report power versus distortion (including 1% and 5% THD), load, frequency and supply conditions; the target is not an already-qualified rating. Higher-power redesign is outside scope.

T04 checkpoint, November 24: [25 W reference review](../../engineering/whole-amp/effects-loop/power-target-review.md) records ten drive points and two near-target timestep checks. Refined nominal result 25.002 W / 1.767% THD; no physical rating. Next qualify the transformer model, including its invalid secondary-DC behavior; preserve overload and wet-mix constraints before choosing RETURN.

T04 checkpoint, November24 (FB-111): [screen-protection revision](../../engineering/whole-amp/effects-loop/protection-review.md) adopts4.7k/minimum10W at R41/R42 after ten completed coupled-model stress runs and104 evidence checks. Target24.536W near5% modeledTHD. Numerical completion does not qualify the pessimistic20kHz response, real magnetics, fault/supply corners or RETURN. T04 remains active. T06 additionally owns the pre-existing D3–D6 contract1N4007/nativeSTTH112 mismatch. PCB strict checks remain234unconnected/68courtyards; chassis/tool fit remains open. [FreeCAD route](../../engineering/whole-amp/mechanical/review/cad-toolchain.md) is verified for native/STEP only.

## T04/T10 checkpoint — November24, FB-112

Independent magnetic parameters and closed/open/return-ratio identity checked across83 AC cases;18 terminal checks; five full0.5s diagnostics. HF refinement exposes a rejected220pF feedback candidate oscillation hidden by coarse timesteps.283 evidence checks pass, but T04 remains ACTIVE: exact transformer/loaded tap/supply/fault behavior and final compensation are unqualified. Keep current native C22/R31. See effects-loop/feedback-review.md and component-selection/evidence/output-transformer-screen-2026-11-24.md under engineering/whole-amp and engineering respectively.

T10 now has a native/STEP current-four-board diagnostic with16 actual mounting holes, geometry/position checks and explicit trial budgets. Main+Reverb requires508×160mm; rotated Power+Control463×180mm against provisional467×160mm.196 footprints lack3D models. This is not final three-board consolidation. Next: exact parts and component envelopes, repack around speaker/tubes/magnetics and supports, then connector assignment/routing. T11 drill clearance deferred by user until November25; no inferred approval.

FB-113 treble priority: current electric build will also see occasional acoustic use. T04 must compare5/10/20kHz response changes and Presence range alongside stability; T06/T10 speaker selection must explicitly consider usable acoustic treble and actual pickup compatibility. Do not infer a flat20kHz response, added tweeter, deleted electric voicing or a numeric tolerance the user did not specify.

## Loaded-tap and P057 checkpoint — November 24

T04 remains active. [Loaded feedback review](../../engineering/whole-amp/effects-loop/loaded-feedback-review.md) records 18 analytic probe controls, seven winding checks, 87 AC cases, four HF bursts and 312 evidence checks. Physical feedback loading does not remove the leakage-sensitive resonance. All 18 tested output damping branches are rejected; keep native C22/R31. Next exact transformer qualification remains necessary before compensation and RETURN closure.

Independent T08–T10 prerequisite: [P057 fit review](../../engineering/whole-amp/pcb-measured-r/review/fc6136-fit-review.md) corrects mixed candidate dimensions and records four incompatible lead-row pitches plus two projected body collisions. Resolve exact capacitor identity/tolerances and replace/repack footprints before populated-board placement. No native routing or drill-access qualification is claimed; actual tool envelope remains deferred to November 25.

## Parts/socket dependency checkpoint — November 24

[Through-chassis card](through-chassis.md) captures FB-114–116 without dropping any of the six requested scopes. T04 remains active; necessary T06/T08 prerequisite work found the C212 dielectric/value error. Its47µF correction is integrated with exact native preservation evidence; footprint/local placement remains a hold. All16 IC/tube references are inventoried with socket gates. See [VAL-024](../../brain/records/VAL-024-socket-bypass-checkpoint.md). Next independent work is exact socket/contact and C212 footprint qualification, while transformer/RETURN closure still requires actual component evidence.

## Exact low-voltage capacitor package checkpoint — November24
T08 prerequisite advanced: seven Panasonic positions now have exact package IDs in source, native sheets and boards;14 selected round plated drill hits match exported Excellon.28 integration checks and18 native package checks pass. A new C212 clearance conflict was repaired in six existing45-degree/H/V trace segments; strict DRC returns to prior counts. T04 remains active, and this is not T08/T10 closure. See [VAL-025](../../brain/records/VAL-025-panasonic-package-checkpoint.md). Next: actual IC/tube sockets, regulator heat/contact/bypass geometry, transformer and HV-capacitor envelopes, then populated three-board repacking. November25 actual drill envelope remains pending.

## Auxiliary-supply checkpoint — November24
[VAL-026](../../brain/records/VAL-026-auxiliary-supply-envelope.md) adds72raw-supply cases,4refinement runs and3unadopted820Ωpreload comparisons. Evidence checks pass;48base cases have engineering flags. Raw-winding/thermal assumptions remain unqualified. Contact screening has not selected a regulator socket. Native CAD unchanged; exact auxiliary magnetics, preload integration, startup/reset, socket/heatsink and all populated-fit gates remain open.

## R215 checkpoint — 24 November 2026

[VAL-027](../../brain/records/VAL-027-preload-native-integration.md):5V preload integrated and native delta/holes checked;72raw-supply runs plus2refinements complete. Minimum-load defect fixed within declared bounds; no new ERC/DRC findings. Transformer range/current, reset release, socket implementation and populated chassis remain open. Current native source hash is recorded in the preload checks, superseding prior byte-preservation claims only for the declared R215 addition. Next: use the existing supervisor/relay-chain candidate review, select exact socket-compatible parts and close brownout behavior; then exact auxiliary transformer and heatsink/contacts. No Chinese purchase-readiness or fabrication claim.

T06/T08 checkpoint: [VAL-028](../../brain/records/VAL-028-control-driver-reset-checkpoint.md) integrates AO3400A drivers and local clamps with native pin/drill/preservation checks and 55 completed bounded runs. U3 reset/carrier remains pending. FB-117 keeps real sockets as the IC default, permitting only documented performance-based exceptions; no exception adopted. Continue exact parts and populated three-board fit; actual drill envelope deferred November25.
