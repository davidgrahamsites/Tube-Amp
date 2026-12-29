# Project status

**December 28, 2026 · FB-549 through FB-554 · Four-board P1 trial.** Open the [four-board gallery](engineering/whole-amp/revision-b-layout/assembly/view/gallery.html) or [P1 assembly](engineering/whole-amp/revision-b-layout/assembly/index.html). P1 uses Main P1, Panel P1, Power and Control P1 and Reverb B. Keep the earlier Main and Power files and the T05 test board separate. T05 integration is open. The trial replaces nine of 154 runs. The [harness](engineering/whole-amp/revision-b-layout/assembly/harness.html) proposal targets 80. T09 has no accepted layout.

The [GerberFiles review](sources/gerberfiles/index.html) led to two corrections. The Reverb B list now excludes the external R605. Panel P1 has three wider J902 pads. See the [fabrication checks](engineering/whole-amp/revision-b-layout/assembly/print.html) for the 436 placement records, 1,028 drill records, revised print proofs, U210 alternative and supplier limits. All seven KiCad files passed the stored board checks. No fabrication release.

The four source views have models at all 707 component locations and 740 part or feature IDs. See the [66 hardware models](engineering/whole-amp/revision-b-layout/assembly/view/hardware.html), [parts comparison](engineering/whole-amp/revision-b-layout/assembly/coverage.html), [part lookup](engineering/whole-amp/revision-b-layout/assembly/packages.html) and [fit review](engineering/whole-amp/revision-b-layout/assembly/fit.html). Check actual leads, plugs, keying, mounting and the independent shutdown circuit. The Mable envelope remains an estimate. Overall build 5/18 (27.8%, +0.0 points). Through fabrication review 5/16 (31.3%, +0.0 points). No signed step changed.

**December 28, 2026 · FB-544 through FB-548 · T09 wiring rejected.** Exclude the [old routing](engineering/whole-amp/mechanical/compact/loom/index.html#decision) from both prototype and production. The earlier 154 paths only passed a geometric check. Replace most cable runs with board connections. Compare repeated assembly and wrong-plug risk. Add readable identification and a clean finish to the board review.

- Overall build plan 5/18 signed off (27.8%, +0.0 points). T09 wiring design 0/1 accepted (0.0%, baseline). No hardware credit. Keep the earlier electrical evidence separate.

**DummyLoad parts review · FB-543 · December 28, 2026.** [Four resistors and one fan](engineering/speaker-load/four-part.html) · [Cost sheet](engineering/speaker-load/four-part.csv). The owner chose four 8 Ω resistors. The ¥65 Taobao plate fits the case envelopes on paper. Plan ¥858.31 including freight or ¥1,553.31 with separate protection allowances. The six selector combinations include an 8 Ω fault that puts 200 W on one resistor. Check the mounting surface, branch currents, thermal limits and independent shutdown. No purchase, powered test or change to build sign-off.

**DummyLoad video review · December 28, 2026 · FB-540 through FB-542.** [Two builds and China listings](engineering/speaker-load/build-comparison.html). Roy’s four-part 8 Ω circuit shares 200 W at 50 W per resistor. The 4 Ω and inferred 16 Ω circuits reach 105 W on one part in a ±5% example. Keep the three-setting requirement. Verify cooling, fault protection and delivered prices before selecting hardware. No change to build sign-off or physical tests.

**T05 design signed · December 28, 2026 · FB-537.** [Effects loop design](engineering/whole-amp/return-carrier/design-review/index.html) · [Sign-off](brain/records/VAL-102-effects-loop-design.md) · [Build tracker](plans/renegade-working-prototype/progress.html#T05). Keep the Mable MATR0206. Carry the 43 added positions into T13 schematic capture and T14 layout. Inspect the two mute paths at T17. Measure both closure times at T18. T06 must handle a U10 bypass fault of 119.616 mA against the 98.600 mA steady limit. Check supply ramps, hot leakage and restart with charged capacitors. Hold purchasing, fabrication and power.

- Overall build plan 5/18 signed off (27.8%, +5.6 points). T05 design 1/1 (100.0%, +100.0 points). Through fabrication and purchase review 5/16 (31.3%, +6.3 points). Physical stages 0/2 (0.0%, +0.0 points). Named bench readings 1/3 (33.3%, +0.0 points).
- Design checks passed for 151/151 pins, 2/2 modeled recoveries, 4/4 stress cases, 64/64 startup clamp cases and 42/42 single resistor opens (each 100.0%, +0.0 points). All 24 loaded send comparisons passed. The separate U10 bypass calculation failed the supply limit. No physical work took place.

**DummyLoad manual sockets · December 28, 2026 · FB-525 through FB-535 and FB-538.** [Design and cost references](engineering/speaker-load/monitor.html) · [Loop A](plans/dummy-load-loop-a/CONTEXT.md) · [calculation journal](docs/design-journal/chapters/scope-link-speaker-load.html#manual-load). Check the exact 100 W parts, cable, cooling, electrical fault detection and source shutdown. No order, app change, hardware test or sign-off.

- Overall 4/18 signed off (22.2%, +0.0 points). Manual load opens 71/71 calculated (100.0%, +0.0 points). Three lost the load and 68 exceeded tolerance. Short positions classified 71/71 (100.0%, baseline). Twenty-one short the input directly and 50 shorten a branch. The model covers four candidate layouts. The earlier 464-case review overlaps two of these. Do not add the results together.

**FB-521 · Fresh startup and wiring · December 28, 2026.** Use the [two-channel start test](engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/choke/entry/window/proof/index.html#permit), [J2 shutdown proposal](engineering/whole-amp/revision-b/sequence-protection/return-feed/index.html), [wiring report](engineering/whole-amp/mechanical/compact/loom/index.html) and [154-path viewer](engineering/whole-amp/mechanical/compact/loom/view/index.html). Check 70 live readings before T1. Keep the retained request and both independent permissions. Require a settled indication before the 500 ms J2 wait. Keep J1102 pin 3 off J2. Use the proposed 8-inch driver, stepped adapter and 383 mm inside height for this fit study only. Leave signed T05 and B1 boards unchanged. Hold purchase, fabrication and power.

- Overall build 5/18 signed off (27.8%, +0.0 points). Through fabrication and purchase review 5/16 (31.3%, +0.0 points). Named bench readings 1/3 (33.3%, +0.0 points). Physical stages 0/2 (0.0%, +0.0 points). Wired cabinet 0/1 physically verified (0.0%, +0.0 points).
- FB-521 replay. Stale readings 936/936 blocked. Loaded, continuous and permission-controlled startups 20/20 for each version of the same case set. Short switch tests 352/352 correct. Eight startup checks 8/8. All 100.0%, +0.0 points.
- FB-521 wiring. Cabinet study 154/154 paths, including 144/144 flexible runs, 8/8 fixed paths and 2/2 local heater links. Check 11,781/11,781 pairs, 305/305 added heater comparisons, 513/513 wrap locations, 28/28 rejected heater errors, 3/3 board comparisons and 154/154 in the viewer. All 100.0%, +0.0 points. Keep the 640 closer pairs and the separate DC support in the fit review.
- FB-521 review paths. Desktop wire view 154/154, direct inspections 7/7, reports 4/4 and local navigation checks 183/183. All 100.0%, +0.0 points. Two heater links and 305 comparisons are included in the 154 paths and 11,781 pairs.
- T06 remains open. The 100 µs detector and 1 kΩ clamp trials failed. Check the actual shutoff, rapid return, retained readings and loaded limits before considering sign-off. Confirm the selected driver, support, terminal, insulation and thermal limits before any build.

**December 28, 2026 · FB-523 and FB-524.** [Speaker load comparison](engineering/speaker-load/index.html) · [China cost sheet](engineering/speaker-load/parts.csv). Keep the USB selector as a reference. Compare passive loads with monitoring separately. Confirm thermal duty, bank faults and independent shutdown before any hardware decision. No physical sign-off.

- Overall build 4/18 signed off (22.2%, +0.0 points). Offline checks completed 464/464 single-resistor open cases (100.0%, baseline). Five lost the entire path. The other 459 retained a path. Of those, 104 stayed inside ±5%. These are fault outcomes. The nine control routes and six lockout cases passed 15/15 (100.0%, +0.0 points). No 200 W bench rating.

**T05 · December 28, 2026 · FB-536.** [Design now and verify on hardware later](plans/renegade-working-prototype/progress.html#next). Continue the send and return circuit review using the measured Mable gain. Check both mute paths on the schematic. Inspect after assembly and measure both on hardware before relying on them. No physical test requested or credited. The active queue supersedes earlier requests to measure the unbuilt circuit.

- Overall build 4/18 signed off (22.2%, +0.0 points). Effects loop bench readings 1/3 (33.3%, +0.0 points). The loaded transformer gain is recorded. Both mute times await hardware.

**T05 · December 28, 2026 · FB-522 · Mable effects return.** [Owner decision](brain/records/DEC-024-mable-return.md) · [sample and K model](engineering/whole-amp/return-carrier/playing-level/sample-fit/index.html) · [gain resistors](engineering/whole-amp/return-carrier/playing-level/resistor-check/index.html) · [bench readings](plans/renegade-working-prototype/progress.html#mable-progress). Keep the received MATR0206. Retain R909 at 5.76 kΩ and RV901 at 5 kΩ. Carry forward the 1,198 and 744 pF effective totals for the next model only. Keep C6 and C9 adjustable. No PCB change, new bench result, order or power approval.

- Overall build plan 4/18 signed off (22.2%, +0.0 points). Through fabrication and purchase review 4/16 (25.0%, +0.0 points). Physical stages 0/2 (0.0%, +0.0 points). T05 bench readings 1/3 (33.3%, +0.0 points). Both physical mute times, installed fit, protection, startup and recovery stay open.
- T05 gain travel 24/24 passed (100.0%, baseline). Audio comparisons expanded from 96 to 168. All 168 passed (100.0%, +0.0 points). Overload comparisons 22/22 finished (100.0%, +9.1 points from 20/22). 19 passed and 3 missed across all settings. All six adjusted 20 kHz endpoints passed. The separate 744 pF model completed six 1 kHz runs. Both 1 kHz overload cases met the window. The two 744 pF switched runs passed 10/10 cycles (100.0%, +0.0 points). Minimum switched margin 0.163 V. Keep the earlier 743 pF solver stop separate.

**T14 · FB-517 through FB-519 · December 28, 2026.** [B1-T selective teardrops](engineering/whole-amp/revision-b-layout/teardrops/index.html). The [new board set](engineering/whole-amp/revision-b-layout/teardrop-review/CONTEXT.md) has 818 tapers at 548 plated holes. Source review 1/1, default trial 3/3 and selective placement 3/3 (each 100.0%, +0.0 points since the prior report). Saved-board and drill comparison 3/3 passed (100.0%, +33.3 points from 2/3). No new warnings. Keep supplier and assembly checks open. Overall 4/18 signed off (22.2%, +0.0 points).

**FB-516 · December 28, 2026.** [Check the ground returns](<engineering/whole-amp/revision-b-layout/return-screen/index.html>). Keep the fitted boards unchanged. Review 17 narrow areas and 37 changes of the nearest ground sheet before considering any new copper. [Record](<brain/records/VAL-100-fitted-returns.md>).

- Overall build plan 4/18 (22.2%, +0.0 points). Board review 3/3, signal projections 1,746/1,746, extra ground holes 3/3, and FX_TRIM resistance comparisons 3/3 (each 100.0%, +0.0 points). Reject the first FX_TRIM path. No new physical credit.
- FB-514. Both high-line runs 2/2, timing runs 20/20, reading combinations 320/320 and independent trials 228/228 passed their respective checks (each 100.0%, +0.0 points). The 800 ms sweep ended with 332/332 complete and two normal starts outside the guaranteed band. Keep the pre-start proof open. [Timing evidence](<engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/choke/entry/window/evidence/summary.json>).

**T05 · December 28, 2026 · FB-515.** [Effects loop operating levels](docs/engineering-reader/prototype-checks.html#mable-required-level). The absolute compression point is optional. Retain the installed gain, overload, protection and recovery checks. The comparison uses existing simulations and loose bench data. No new hardware result or sign-off.

**383 mm cabinet study · December 27, 2026 · FB-514.** Review the [compact arrangement](<engineering/whole-amp/mechanical/compact/index.html>) and the [3D cabinet](<engineering/whole-amp/mechanical/compact/view/index.html>) to check space in the fixed electric cabinet. Use the full 155 mm cover limit. Keep the earlier 10-inch speaker comparison. The new 8-inch profile and stepped ring are fit trials. Check the 14 mm heater control limit, charge components, remaining wiring, tank pickup, frame, terminals and ventilation. [Check L1](<engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/choke/index.html>) at the drawing limits. Reject 400 and 800 ms. Test the additional 680 Ω step with commands at 1.10, 3.00 and 3.40 s. Keep an independent pre-start check, contact ratings, saturation and heat open. The cabinet measurements and B1 boards have not changed. Keep purchasing, drilling, fabrication and power on hold.

- Overall build 4/18 signed off (22.2%, +0.0 points). Fabrication and purchasing 4/16 (25.0%, +0.0 points). Assembly and commissioning 0/2 (0.0%, +0.0 points).
- Current model 2,621/2,621 static checks, 1,554/1,554 driver checks, 69/69 unwired movements, 3/3 full-size AC fuse spaces and 2/2 power trunk clearances passed (each 100.0%, +0.0 points from the latest report). The 70 groups include the pilot, six rear jacks, R605 and eight additional charge positions. The 111 envelopes pass at ±1 mm. At ±1.5 mm, 180 checks fall below 5 mm. Keep the wiring and installation open. Installed cabinet 0/1 (0.0%, +0.0 points). No powered or bench fit credit.

**T06 startup · December 27, 2026 · FB-514.** [Check both high-line starts](<engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/highline/index.html>). All four delayed-pulse starts reached 14 s. The 132 and 242 V cases had at least 5.585 mV of modeled margin. Keep the original circuit and the two-port simulation correction. All 24 cases passed. Keep the choke pulse, signal isolation, device heating and physical interlock checks open. [Record](<brain/records/VAL-099-high-line-and-cabinet.md>).

- Overall build plan 4/18 (22.2%, +0.0 points). High-line starts 2/2 (100.0%, +100.0 points from FB-513). Starts with delayed pulses 4/4 (100.0%, +50.0 points from FB-513). No physical sign-off.

**T06 · December 27, 2026 · FB-512 and FB-513.** [Shutdown and live-load checks](<engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/index.html>) · [LRS-75-24 placement](<engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/guard/fit/placement/index.html>) · [tray and inlet bay](<engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/guard/fit/placement/tray/index.html>) · [AC protection](<engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/ride/surge/inhibit/pilot/index.html>) · [record](<brain/records/VAL-098-current-response.md>).

- Overall build 4/18 signed off (22.2%, +0.0 points). Fabrication and purchasing approval 4/16 (25.0%, +0.0 points). Physical stages 0/2 (0.0%, +0.0 points).
- The revised feed cleared 626/626 simulated rows including case 208. All 44 warm rows passed. [Cold sequence](<engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/index.html#starts>) passed 4/4 before pulsing and 2/4 with delayed pulses. High-line peak checks passed 10/10 separately. The first 132 and 242 V pulse runs stopped. See FB-514 for the completed replacements. All 16 additional simulation controls remain excluded. See [diagnostics](<engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/balance/index.html#retries>). The revised 24 V demand fits with delayed pilot power.
- The reported 383 mm cabinet misses the 435.3 mm model minimum. Separate AC protection adds heat and space. Keep T05, T06, T14 and release holds. No physical sign-off or purchase.

**T06 · December 27, 2026 · FB-509 through FB-511.** [Design and six original misses](<engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/guard/index.html>) · [independent control](<engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/guard/index.html#upgrade>) · [rapid loss](<engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/ride/index.html>) · [power budget](<engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/ride/power.html>) · [fit](<engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/guard/fit/index.html>) · [record](<brain/records/VAL-097-independent-shutdown.md>).

- Whole amplifier 4/18 signed off (22.2%, +0.0 points). Progress toward fabrication and purchasing approval 4/16 (25.0%, +0.0 points). Physical stages 0/2 (0.0%, +0.0 points). T06 remains open. No hardware, orders, layout or release changes.
- Original T06 feed tests 145/145 passed (100.0%, +0.0 points since the last report). Extra load profiles 16/16 passed. Shared controls 140/140 passed when independently observed. Both rapid drops cleared. Cold starts 8/8 and timed range transfers 2/2 passed. These are simulations.
- The combined set finished 235/235 (100.0%, +0.0 points). 234/235 passed (99.6%). Current-only case 208 missed a nearly unchanged load at 300 V. The independent signal cleared 24/24 cases. Three welded switches defeat shutdown. The larger 24 V supply passed 6/6 steady and 6/6 DC startup calculations. Check mounting, heat, AC input, independent power and actual timing before release.

**T05 · December 27, 2026 · FB-508.** [Effects loop test driver mount](docs/engineering-reader/prototype-checks.html#mable-driver-cart). The five loose items remain on hold. No changes to the cart or purchases. Look for the LM1875T board with a suitable insulated heat sink installed. No bench run or sign-off.

**FB-507 · December 27, 2026.** [DIY effects loop driver cart](docs/engineering-reader/prototype-checks.html#mable-driver-cart). Verified one of each of five listed items. Listed subtotal ¥70.52 before shipping. No purchase. Confirm assembled board, arrange the M3 mount and check wiring and support supplies. The full-level test still needs a protected fixture. No bench run or sign-off.

**FB-503 and FB-504 · December 27, 2026.** [Complete driver and probe listings](docs/engineering-reader/prototype-checks.html#mable-market). BRZHIFI STK499-140 is a complete ¥341 option. A Songjiang probe at ¥648 lacks verified ratings. Prefer the documented ¥800 Hantek for comparison. No purchase, bench run or new sign-off.

**FB-505 and FB-506 · December 27, 2026.** [Three BuildWithTrace Shorts](engineering/circuit-workflow/buildwithtrace.html). Reviewed 3/3 (100.0%, +0.0 points since the caption review). Keep the existing T05 capacitor checks and T14 slot checks. Skip memory trace tuning. No hardware change or sign-off. Overall 4/18 (22.2%, +0.0 points).

**FB-499 and FB-500 · December 27, 2026.** [Driver mounting and the differential probe](docs/engineering-reader/prototype-checks.html#mable-driver-parts). The board seller lists the LM1875 mica sets and the GD66 grease. The M3 screw needs a compatible tapped hole. The ¥800 HT8050 is the preferred probe candidate. No purchase, bench run or new sign-off.

**T06 · December 27, 2026 · FB-501 and FB-502.** [Cutoff and choke report](engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/leakage/index.html) · [replacement reset](engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/duplex/index.html#replacement) · [decision](brain/records/VAL-095-leakage-and-screen-choke.md). Overall 4/18 (22.2%, +0.0 points). Through fabrication and purchase review 4/16 (25.0%, +0.0 points). Physical build and validation 0/2 (0.0%, +0.0 points). T05 and T14 remain active. T06 stays open.

- The revised gates and discharge network met all 84 previous feed challenges. The current after the deadline stayed at or below 51.274 µA. The test includes the independent switch. Six of the 145 final cases failed under excess leakage or lost voltage detection.
- Eight final starts reached 267.108 V. Carry the 60 Ω L1 trial forward only with insulation, saturation and pulse evidence. Keep the 75 Ω reference. The screen choke and signal chokes have different duties.
- All 280 single logic override tests preserved shutdown. Shared overrides missed 50 of 140 cases. Keep physical timing, hot leakage, heat, stress and independent power on hold.

**T06 · December 27, 2026 · FB-496.** [Shutdown decision](brain/records/VAL-094-supervisor-and-series-cutoff.md) · [full feed results](engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/index.html) · [progress](plans/renegade-working-prototype/progress.html#T06). Overall build 4/18 (22.2%, +0.0 points). Through fabrication and purchase review 4/16 (25.0%, +0.0 points). Physical build and validation 0/2 (0.0%, +0.0 points). T05 and T14 remain active. T06 stays open.

- The supervisor calculation covered 1,024/1,024 corners. Use 10 µs only for qualified drops. Maximum modeled delay to clear was 6.408 µs.
- The receiver study completed 137/137 runs. The backup study completed 408/408 runs including adverse controls. The full feed met 150 µs in 22/22 cases at 10 µs and 22/22 at 60 µs. Seven cases missed at higher delays. All four revised full starts passed.
- Verify common faults, slow voltage loss, power, drive timing, insulation, leakage and switch stress before release. No hardware changed.

**FB-497 and FB-498 · December 27, 2026.** [LM1875T cooling and board options](docs/engineering-reader/prototype-checks.html#mable-driver-cooling). Keep the yellow split DC module as the candidate. The CHINT RAD-NJG2-034 is a ¥36.80 candidate. Verify mounting and the thermal limits first. No purchase, bench run or new sign-off.

**FB-495 · December 27, 2026.** [LM1875T Taobao test driver candidate](docs/engineering-reader/prototype-checks.html#mable-driver-source). The dual 25 V DC recommendation falls within the GPD-3303S range. Listed at ¥28 plus ¥8 shipping. Confirm the assembled board and heat sink. No purchase, powered test or additional sign-off.

**T05 · FB-494, December 27, 2026.** [Full-level distortion and headroom plan](docs/engineering-reader/prototype-checks.html#mable-full-level). Keep the temporary load for low-level checks. Verify the driver, winding-current protection, covered load, differential input ratings and distortion floor before higher drive. No new bench run. Overall 4/18 signed (22.2%). Previous matched check 35/35 (100.0%).

**FB-487, FB-488 and FB-490 · December 27, 2026.** Read [the Mable progress panel](plans/renegade-working-prototype/progress.html#mable-progress) and [the circuit decision](brain/records/VAL-093-return-and-shutdown.md). Overall plan 4/18 (22.2%). Through purchase and fabrication 4/16 (25.0%). Assembly and final testing 0/2 (0.0%). T05 and T14 stay active. Twelve tasks remain through release. No fabrication, ordering or energizing approval.

- **T05 bench credit.** Loaded 1 kHz gain recorded. Both mute closure times remain open. This gives 1/3 named readings (33.3%). Retain the [35/35 input and output pairs](engineering/scope-link/evidence/2026-12-27-mable/matched-input/index.html) (100.0%). At 1 kHz the final gain was 14.39×. Keep the sample for development. The observed range does not qualify the complete return.
- **T05 simulations.** The [original winding trials](engineering/whole-amp/return-carrier/playing-level/reserve/index.html) completed 120/120 new tone sweeps, 13/13 pulse cases including the legacy grade, 17/17 short averaged cases and 2,880/2,880 sustained cycles (100.0% each). Twelve pulse cases passed. The old 25 ppm/°C gain parts failed. Sixteen short averaged cases passed. The 778.35 pF trial missed. All four 36 ms tests stayed inside. At 5.76 kΩ the 780 and 779.4 pF upper margins were 141.48 and 27.53 mV. Keep 5.76 kΩ. Require 10 ppm/°C on R909–R911. Leave C6 and C9 adjustable. The [lower ratio](engineering/whole-amp/return-carrier/playing-level/reserve/winding/index.html) completed 12/12 AC cases, 22/22 balance points and 4/4 transients (100.0% each). Its successful 743 pF value remains conditional.
- **T06 models.** The [receiver](engineering/whole-amp/revision-b/sequence-protection/start-slew/independent/index.html) finished 150/150 runs. The [pickup study](engineering/whole-amp/revision-b/sequence-protection/start-slew/sense-audit/index.html) checked 256/256 combinations and finished 21/21 runs, including four deliberate failures. The [dual shunts](engineering/whole-amp/revision-b/sequence-protection/start-slew/independent/twin/index.html) finished 49/49 runs. All three sets are 100.0% complete. Two timing misses and five intentional defeats remain in the dual-shunt set. The longest seven-resistor supervisor result was 149.885 µs against 150 µs. Seek a supervisor delay at or below 90 µs. Keep common refresh failure, isolation, leakage, pulse stress and the new supply branch open.
- **Other chats.** Checked the matched Mable evidence and the [audio-band board review](engineering/whole-amp/return-carrier/switch-coupling/sections/index.html). Keep the physical reading, electrical simulation and local field model separate. Check for new project chat evidence during active work.

**T05 · Matched transformer gain · December 27, 2026 · FB-491 and FB-492.** [Measured gain and both winding records](engineering/scope-link/evidence/2026-12-27-mable/matched-input/index.html). Overall build 4/18 (22.2%). Through release 4/16 (25.0%). Assembly and final testing 0/2 (0.0%). This test finished 35/35 points (100.0%). Reported counts were 6, 13, 20, 26, 29 and 35 of 35. All five ramps stayed above the 1 dB loss threshold through 1.00 Vpp generator setting. The 1 kHz top point paired 277.24 mV RMS in with 3.990 V RMS out, or 14.39×. Both outputs read off. T05 has one of three named bench readings in hand. Two physical mute closure times remain. Verify the installed gain, filter, recovery and ratings before sign-off. Use a covered, rated test setup to investigate higher levels.

**December 27, 2026 · FB-483 and FB-489.** [T05-K through 20 kHz](engineering/whole-amp/return-carrier/switch-coupling/sections/index.html). Both copper sections finished (2/2, 100.0%). Both 20 kHz sections met the solver limit. Neither established stable differential pickup. Loaded audio response 90/90 checked (100.0%). The 780 pF trial changed −0.212 to +0.115 dB at 20 kHz relative to 1 kHz. Keep T05 and T14 open. Overall build plan 4/18 (22.2%). Through release 4/16 (25.0%). Assembly and final testing 0/2 (0.0%).

**FB-480 · December 27, 2026.** [T05-K pickup](engineering/whole-amp/return-carrier/switch-coupling/index.html) finished 12/12 frequency points (100.0%). Both meshes stopped before convergence. The maximum difference was 13.94 dB. All 6/6 copper checks passed (100.0%). Keep T05 and T14 open. The next field check needs stable differential pickup over successive mesh passes. The build stays at 4/18 (22.2%). Release review stays at 4/16 (25.0%). Assembly and final testing stay at 0/2 (0.0%).

**FB-470 · December 27, 2026.** Read [whole-amp progress](plans/renegade-working-prototype/progress.html#work) and [the simulation decisions](brain/records/VAL-090-simulation-recovery.md). The four T05 runs and 42 stopped T06 settings now finish. Two return trials missed their window. No additional sign-off. Keep the physical holds.

**Progress comparison for the next report.** Overall build plan 4/18 (22.2%). Through purchase and fabrication review 4/16 (25.0%). Assembly and final testing 0/2 (0.0%). Twelve tasks remain through release. T05 and T14 remain active.

- [T05 switching](engineering/whole-amp/return-carrier/playing-level/recovery/index.html). 4/4 finished (100.0%). Two passed and two missed the voltage window. The 5 ns confirmation finished 4/4 and 72/72 cycles. The complete 780 pF comparison cleared both loads. The 376 kHz full run also passed at 5 ns. All 1,288 loaded frequency comparisons, eight DC comparisons and 5/5 error checks passed. All 6/6 pulse sources and circuit identities matched (100.0%). Keep 1,198 and 780 pF effective bank totals for the next study. C6 and C9 remain adjustable. Check loaded Mable gain at 1 kHz, polarity, both mute closure times, installed response, startup and overload.
- [T06 power](engineering/whole-amp/revision-b/sequence-protection/start-slew/recovery/index.html). All 6/6 original stopped cases and 42/42 matching settings recovered. Original coverage now 133/133 (100.0%) from the earlier 91 completions and 42 replacement runs. The separate 14/14 controls and 14/14 refined checks passed. The extra all-tight experiment finished 0/14 (0.0%). The three charged faults with both fast paths lost still need independent protection. Check total delay, isolation, device ratings and heat.

**FB-469 · December 27, 2026.** See the [whole plan and task results](plans/renegade-working-prototype/progress.html#work) and [decisions](brain/records/VAL-089-prototype-desk.md). No additional sign-off. T05 and T14 remain active. Twelve tasks remain through the purchase and fabrication decision. Inspection, assembly and commissioning follow. No release for purchase, drilling, fabrication or power.

**Progress comparison for the next report.** Overall build plan 4/18 (22.2%). Through board and parts release 4/16 (25.0%). Assembly and final testing 0/2 (0.0%). All 14 open tasks have linked results and remaining work (100.0%). All 18/18 task links opened the correct section (100.0%). These are task counts. Do not infer hours remaining.

- [T05 loaded return](engineering/whole-amp/return-carrier/playing-level/index.html). 90/90 tone sweeps passed. All 20 averaged transient runs finished. The direct pulse comparison finished 0/2 and the separate receiver comparison finished 0/2. Keep C6 and C9 adjustable. The 780 pF trial has 88.8 mV of estimated lower margin. The first shunt JFET model stopped both comparisons. Resolve its response to pulse edges. Confirm actual loaded Mable gain at 1 kHz, polarity, both mute closure times, startup and overload.
- [T06 power](engineering/whole-amp/revision-b/sequence-protection/start-slew/index.html#backup). 91/133 attempts completed (68.4%). Retain the 42 solver stops including retries. All 12 charged faults ran. Nine cleared and three failed. A separate switched 105 Ω gate path cleared those three in 3/3 trials after a forced command. Check total delay, the independent control path, pulse ratings and heat.
- [T07 spring](engineering/whole-amp/revision-b/reverb-desk/index.html). Checked 216/216 selector states, 9/9 control cases and 36/36 spring comparisons. Use one external 220 Ω R605 for the trial. Keep pedal faults, mechanical support and actual tank current open.
- [T08–T12 fitted B1](engineering/whole-amp/revision-b-layout/build-review/index.html). Compared 449/449 positions, 182/182 contacts, 354/354 panel positions, 14/14 mounts, 5/5 fit sheets and 262/262 routed nets. Of the panel positions, 204 cleared every rear bend and none cleared every front bend. Check actual access and thermal limits.
- T13–T15. Checked 109/109 native files, 1,108/1,108 pin functions and 55/55 sheets. Standard rule checks passed on 3/3 boards. Classified 200/200 extra warnings. Matched 1,010/1,010 holes and slots. Detected 7/7 seeded errors.
- T16. Reviewed 136/136 public listing records. Of these, 114 showed enough stock and 22 showed zero. Another 82 part numbers lack this stock check. Earlier pack prices and stock matched 56/218 price lines (25.7%). The CNY 741.22 subtotal omits 162 lines, the separate return trial and unpriced work.
- T17–T18. Offline record checks passed 2/2 and 11/11. Keep the actual inspection and commissioning results blank. No physical work has passed.

**FB-466 and FB-468 · December 27, 2026.** Read [whole-amp progress](plans/renegade-working-prototype/progress.html) first. Four of 18 tasks are signed off. Twelve remain through the purchase and fabrication decision. Assembly and commissioning follow. The effects return (T05) and B1 layout (T14) are active. Three circuit tasks, five parts and fit tasks and four drawing and release tasks remain open. Completing T05 would give 5 of 18 (27.8%). Require the loaded 1 kHz transformer reading and both mute-switch closure times. Finish return level, tone, protection, startup and overload checks. Count sign-offs separately from engineering trials and hours.

Use the [T05-K board](engineering/whole-amp/return-carrier/revision-k/index.html), [simulations](engineering/whole-amp/return-carrier/feedback-response/index.html), [Samsung check](engineering/whole-amp/return-carrier/c148-review/index.html) and [decision record](brain/records/VAL-088-u1b-peak.md). R219 is 10 Ω. R220 is 267 Ω. Keep R17 and C148 unchanged. The nominal positive offset peak fell from 21.005 to 11.104 mV. The U1B minimum phase margin rose to 63.30°. U1A decreased to 59.19°. Keep joint quality, transient recovery in hardware and mounted heat open. No purchase, fabrication or power approval.

**Progress comparison for the next report.** Overall build plan 4/18 (22.2%). C148 and U1B review 5/5 (100.0%). Through board and parts release 4/16 (25.0%). Assembly and final testing 0/2 (0.0%). The last two measures split the same 18 tasks. The K change closes no numbered task. Three pad patterns each used 243 cases per terminal. The K model has 72 verified circuits, 144/144 loop checks and 432/432 signed steps passed. The saved project and replay match all 30 files, 799 pin functions, 608 links and 2,448 plotted shapes. No KiCad rule findings.

**FB-464 · T05-H U1B board verification · December 27, 2026.** Use the [H project](engineering/whole-amp/return-carrier/feedback-layout/board/T05_Return.kicad_pro), [layout comparison](engineering/whole-amp/return-carrier/feedback-verification/index.html) and [electrical recheck](engineering/whole-amp/return-carrier/feedback-recheck/index.html). The three historical footprint warnings are resolved on H. All 799 pin functions, 608 links and 2,448 plot shapes matched. The 128 part-limit cases passed. U1B reached 56.22° minimum and a 21.005 mV nominal peak for a 10 mV offset. Keep the C148 soldering, recovery, switching, cooling and hardware holds.

FB-464 report counts. Overall build 4/18 (22.2%). U1B board revision 5/5 (100.0%). Six circuit checks rerun 6/6 (100.0%). Footprints 3/3, loop and step pairs 16/16, tolerance cases 128/128, local copper 16/16 and matched audio 8/8. B1 starts 8/8 and reduced distortion 64/64 reproduced. Ground estimates reuse the verified B1 meshes. Keep the earlier conditional C26 failure open.

**Two capacitor layouts · December 27, 2026.** Read [C29 and C30 cooling](engineering/whole-amp/revision-b-layout/installed-heat/reservoir.html) and the [heat balance](engineering/whole-amp/revision-b-layout/installed-heat/evidence/cooling.json). Each layout has 96 verified pairs. The 132 V Drive limit case with restricted board cooling and uneven case cooling reaches 111.94 °C on the combined drawing and 111.90 °C on the film bank. The 0.038 °C difference is smaller than the grid change. The wider +15 V drawing has board temperatures only. Keep case temperatures, actual cooling and capacitor life open.

**Main contact currents · December 27, 2026.** Open the [contact report](engineering/whole-amp/revision-b-layout/terminal-flow/index.html) and [heat map](engineering/whole-amp/revision-b-layout/heat-map.html#view). Two warm replays matched 378 component currents each. At J1007 pin 2 the 220 V Clean case gave 4.412 mA RMS. The 132 V Drive case gave 4.787 mA RMS. Read the 11 paths as separate model comparisons. Hold DR_HALF. Keep the rejected ARM64 Clean replay. All 321 heat records matched. Under restricted cooling all 24 nominal loads on each 0.5 mm Power grid exceeded 105 °C somewhere on the copper. Use [the peak records](engineering/whole-amp/revision-b-layout/installed-heat/evidence/installed-peaks.json) for land and board temperatures. Confirm case temperatures separately.

**T05-H feedback layout · December 27, 2026.** Open the [board finder](engineering/whole-amp/return-carrier/feedback-layout/index.html#board) and [KiCad project](engineering/whole-amp/return-carrier/feedback-layout/board/T05_Return.kicad_pro). The [FB-460 trial](brain/records/VAL-086-six-design-checks.md) now has its own complete board. All 799 pin functions and 608 links matched. KiCad reported zero electrical, layout and schematic parity findings. All 2,448 aperture checks passed. Three 0603 parts and one via were added. No inherited position moved. H has no thermal rating. Keep [the G heat result](engineering/whole-amp/return-carrier/revision-g/flow/index.html) separate. R219 and R220 use C861432. C148 uses C33353. Keep sourcing, start, stability, cooling and operation on hold.

**Preamp heat comparison · December 27, 2026.** Open [the paired 132 V cold starts](engineering/whole-amp/revision-b/sequence-protection/pass-heat/index.html). Reject the abrupt case at 48.685 V regulator difference. The 2 ms ramp limits the modeled peak to 13.675 V. The first pass transistor absorbs 21.939 J over 7 s. The other two controlled cases cover only 120 ms each. Keep installed cooling, pulse ratings, startup faults and [220 V winding protection](engineering/whole-amp/revision-b/sequence-protection/index.html) open.

**T05-G current and heat · December 27, 2026.** Open the [heat and current map](engineering/whole-amp/return-carrier/revision-g/flow/index.html#flow). The G supply budget and an older F waveform give 0.900764 W on the board, including 4.550610 mW on 31 nets. The U2 pad peaks at 40.104 °C in open air and 85.260 °C with restricted cooling. Inspect [the 284 pad readings](engineering/whole-amp/return-carrier/revision-g/flow/evidence/heat.json) and [194 terminal groups](engineering/whole-amp/return-carrier/revision-g/flow/evidence/current.json). The 146 other nets lack an assigned current. Keep the physical board, internal temperatures and installation on hold.

**FB-460 · Six design checks · December 26, 2026.** Open the [report](engineering/circuit-workflow/six-checks.html), [separate U1B sheet](engineering/whole-amp/return-carrier/feedback-trial/index.html) and [decision record](brain/records/VAL-086-six-design-checks.md). All six model checks finished. The original U1B failed the phase margin screen. C26 exceeded the 105 °C limit at high line with 2% more turns. Carry the trial feedback network and the 100 °C case ceiling forward. Keep restart blocked. No purchase, fabrication, connection or power release.

FB-460 report counts. Overall build 4/18 (22.2%). Design checks 6/6 (100.0%). Ground 6/6 meshes and 1/1 separate capacitor solve. The direct trial gives 3.586 µΩ at 0.10 mm. Filter 216/216. Noise 7/7. Distortion 50/50 base and 14/14 additional runs with 32/32 numerical checks. Supply 8/8 simulations with a conditional failure. C26 85/85 pad comparisons. U1B baseline failed 8/8. Trial passed 8/8 plus 32/32 tolerance checks. Trial KiCad connectivity 799/799 pins with three footprint warnings. Physical checks remain open.

**Power board comparison · December 26, 2026.** Read the [route comparison](engineering/whole-amp/revision-b-layout/direct-return/index.html) and [85 matched results](engineering/whole-amp/revision-b-layout/direct-return/evidence/comparison.json). The [wider-feed candidate](engineering/whole-amp/revision-b-layout/audio-review/power/PowerControl_B.kicad_pro) retains the 2.491259 mΩ return between J1107.1 and C29.2. All 17 pilot cases show a lower front peak than the original film layout. The 132 V Drive example still reaches 122.75 °C on the restricted model. Retain the 0.507 mm film lead allowance shortfall and the heat hold.

**T05-G native project · December 26, 2026.** See the [finder](engineering/whole-amp/return-carrier/revision-g/index.html#board), [KiCad project](engineering/whole-amp/return-carrier/revision-g/board/T05_Return.kicad_pro) and [30-file seal](engineering/whole-amp/return-carrier/revision-g/evidence/seal.json). A fresh replay verified 20 sheets, 288 positions and 604 of 604 links. All 2,430 land and stencil plot checks passed. No rule findings or parity errors. The 38.1 kΩ SET pair and four 267 Ω OUT resistors clear the modeled 5 mA low edge. Keep the [startup and single-fault holds](engineering/whole-amp/return-carrier/revision-g/transitions/index.html). The wider J1102 trace clears all [464 static comparisons](engineering/whole-amp/revision-b-layout/series-load/index.html#full39) at 50 mΩ per contact. U6 pin 5 retains only 2.192 mV at 198 V. Keep the [winding study](engineering/whole-amp/revision-b/sequence-protection/index.html) separate. No order, fabrication, connection, bench or energizing release.

**Video design review · December 26, 2026.** Read the [20 comparisons](engineering/circuit-workflow/rosenberg.html) and [source record](sources/rosenberg/CONTEXT.md). All 20 caption tracks reviewed. Keep the NT630 reference paths. Compare AC loss in both T05 filter legs, confirm the installed tank returns, check local U1 stability and save individual distortion terms on the next rating sweep. The [eight filter cases](engineering/circuit-workflow/evidence/rosenberg-filter.json) are sensitivity calculations only. Keep the separate B1 and T05-G holds. No change to hardware, parts or CAD.

**Ground trial and J2 load · December 26, 2026.** Compare [the diagonal return](docs/design-journal/chapters/bottom-power-packaging.html#film-return) with the [ground calculation](engineering/whole-amp/revision-b-layout/ground-return/evidence/ground.json). KiCad passed on the isolated [Power drawing](engineering/whole-amp/revision-b-layout/ground-review/power/PowerControl_B.kicad_pro). The 0.075 mm J1107.1 to C29.2 result fell from 12.508360 to 7.585979 mΩ. The combined set gave 4.168867 mΩ. Keep the wider divider and shorter route as separate trials. Read [the T05-F control](engineering/whole-amp/revision-b/return-safing/logic.html), [the series option](engineering/whole-amp/revision-b/return-safing/feed.html) and [the U6 comparison](docs/design-journal/calculations/current-power-packaging.html#t05-j2-current). At +39 mA, row 61 retains only 4.062 mV above 16 V. Keep physical release, power and restart on hold.

**Combined and film current maps · December 26, 2026.** Open [the current map](engineering/whole-amp/revision-b-layout/current-map.html#view). Each board set has 266 paths and 24 electrical cases. All 3,360 assigned and 3,024 unavailable entries per set passed the offline display check. The 0.075 mm J1107.1 to C29.2 ground return rose from 4.168867 mΩ to 12.508360 mΩ on the film board. Keep 38612d0dcb10 separate from its parent. Check the return detour near JP025. Do not use these electrical probes as thermal or hardware approval.

**Film bank trial · December 26, 2026.** Review [the Power trial](engineering/whole-amp/revision-b-layout/film-fit/index.html) against [the combined set](engineering/whole-amp/revision-b-layout/mated.html). Only the Power PCB file differs in the 59 signed files. The trial moves 56 parts. Opposing 0.25 mm center shifts leave 10.010 mm between cases. Opposing 0.50 mm shifts fail ten pairs. The lead fit still lacks 0.507 mm of radial travel. Keep the trial on hold. The [earlier plug trial](engineering/whole-amp/revision-b-layout/plug-heat.html) now has 107 of 107 field pairs in the model cache. Its hottest C30 pad reaches 96.403 °C and 123.142 °C on the 0.5 mm grid at 132 V Drive for target and weak cooling. Keep that result with the plug trial only.

**Main panel clearance · December 26, 2026.** Open [the interactive clearance check](engineering/whole-amp/revision-b-layout/panel.html). All eight latch projections clear their neighbors. All 300 connector pairs clear in the board view. A 12 mm front turn crosses the wall by 0.99 mm after 2 mm more travel. The 117 mm outer height is a study only. Use the [combined boards](engineering/whole-amp/revision-b-layout/mated.html) and [film spacing comparison](engineering/component-selection/power-film/spacing-review/index.html). No release.

**Combined KiCad check · December 26, 2026.** Open [the three current review boards](engineering/whole-amp/revision-b-layout/mated.html). Use the 8-layer Power and Control drawing with the wider BRK_OUT route, the 6-layer Main latch change and the 4-layer Reverb plug change. All 55 sheets and three boards passed the enabled checks. The previous drawings remain controls. Check [the effects return comparison](engineering/whole-amp/return-carrier/installed.html) separately. Keep heat, cabinet fit, capacitor spacing, the 220 V winding and discharge faults open. No procurement, fabrication, connection or power release.

**Three review boards and plug trial · December 26, 2026.** Open [the boards and feed detail](engineering/whole-amp/revision-b-layout/early-feed.html). Both 55-sheet configurations use the 8-layer Power and Control and 6-layer Main projects. Use [the separate 4-layer Reverb trial](engineering/whole-amp/revision-b-layout/plug-review/reverb/Reverb_B.kicad_pro) for plug fit. The original Reverb drawing remains the heat comparison source. The [218 measured pairs](engineering/whole-amp/revision-b-layout/channel-space/index.html) clear the stated 0.15 mm case. Check the remaining slot width and the separate Power H4 support. Keep the [C12 charge fault](engineering/whole-amp/revision-b/early-discharge/index.html), [T05-F input fault](engineering/whole-amp/revision-b/transition-fix/index.html) and heat checks open. No procurement, fabrication, assembly, connection or power release.

**T05-F contact study · December 26, 2026.** Inspect the [T05-F board](engineering/whole-amp/return-carrier/contact.html). The 34 connected nets and the intentional open match the drawing. J7 is a pair of pads. A separate normally open contact would disconnect the R1 feed. R18 and R19 add 499 Ω per input. The [80 fixed heat cases](engineering/whole-amp/return-carrier/contact.html#power) do not resolve the [muted input and supply collapse](engineering/whole-amp/revision-b/transition-fix/index.html). Keep the owner's test equipment separate. Hold procurement, fabrication, assembly, connection and power.

**Return input and repeated overloads · December 26, 2026.** Compare [the two input boards](engineering/whole-amp/return-carrier/input-change.html). The [T05-E map](engineering/whole-amp/return-carrier/heat-e.html#map) covers the new R17 lands. The [separate R17 load](engineering/whole-amp/return-carrier/heat-e.html#r17) added 5.47 °C in the highest case. The [power loss review](engineering/whole-amp/revision-b/control-rail/index.html) still holds operation. J2 uses a 1.15 mm drill. The [220 V direct simulation](engineering/whole-amp/revision-b/sequence-protection/index.html) reached 265.716 mA at the third opening against a 264 mA limit. Keep purchase, fabrication, hookup and power on hold. Treat the owner's effects-loop test assembly separately.

**T05 power-loss hold · December 26, 2026.** Keep the [T05-D carrier](engineering/whole-amp/return-carrier/revision-d/board/T05_Return.kicad_pro) unpowered. Like T05-C, it connects the 47 µF C2 directly to U1 pin 5. A sudden supply fall can leave stored charge at this input. The [TI TLV9152 limit](https://www.ti.com/lit/ds/symlink/tlv9152.pdf#page=9) requires input current limiting. Check the remaining U1 and U2 signal paths separately. Treat the owner’s test assembly as a separate configuration.

**T05-D native and capacitor update · December 26, 2026.** The [separate T05-D study](engineering/whole-amp/return-carrier/revision-d/board/T05_Return.kicad_pro) retains all 145 pins. All 114 links are routed. Review the [R5 and R6 selection](engineering/whole-amp/return-carrier/resistor-grade/index.html). Both T05-C [long averaged runs](engineering/whole-amp/return-carrier/timing.html#held) passed. The earlier switched failure still stands. Use the [revised C29 and C30 calculator](engineering/whole-amp/revision-b-layout/discharge-cans.html). Keep both cooling paths clear. The owner's effects-loop setup is unchanged.

**Switched filter and heat update · December 26, 2026.** Reject the common 1,198.698 and 781.281 pF pair for the full material range. The [376 kHz test](engineering/whole-amp/return-carrier/timing.html#pulses) failed cycles 14 through 18. The [three-tone study](engineering/whole-amp/revision-b/revised-filter.html) passed 162 averaged comparisons without the board capacitance. Keep the [active control change](engineering/whole-amp/revision-b/control-switch/index.html) out of the circuit. Open the [revised heat maps](engineering/whole-amp/revision-b-layout/discharge-heat.html) for all three boards. These are model results. The effects-loop tests belong to the owner.

**T05-C capacitance and control limits · December 26, 2026.** Open the [copper map and parts calculator](engineering/whole-amp/return-carrier/timing.html). The two uncorrected low cases missed by 162 and 224 mV. The fixed-bank trial left 145 and 389 mV at cycle 18. Keep the long test separate. The [fast power-loss study](engineering/whole-amp/revision-b/control-bounds/index.html) still needs advance shutdown. Keep the native board and owner test setup unchanged.

**Separate C30 discharge · December 26, 2026.** Open the [Power and Control project](engineering/whole-amp/revision-b-layout/discharge-review/power/PowerControl_B.kicad_pro) and [branch comparison](engineering/whole-amp/revision-b-layout/discharge.html). The new board passed the configured checks. Use it with wider Main and B1 Reverb for review. Each of the 47 trace opens left a modeled path for both cans. A broken terminal can still leave charge. Keep [the passive clamp](engineering/whole-amp/revision-b/control-recovery/index.html) separate from T05-C. Fabrication and power remain on hold.

**Matched return heat and gain · December 26, 2026.** Inspect the [T05-C heat viewer](engineering/whole-amp/return-carrier/heat-c.html#map), [15.75 V study](engineering/whole-amp/return-carrier/rail-heat.html) and [fixed-trim reader](engineering/whole-amp/revision-b/fixed-audio.html#replay). T05-C shows a maximum absolute pad change of 0.05648 °C across 75,696 matched part comparisons. The 15.75 V study uses two direct switching histories at one endpoint. Keep all hardware and operating holds.

**Return board mounting study · December 26, 2026.** Open the [T05-C mounting comparison](engineering/whole-amp/return-carrier/pads.html). The updated local footprint meets the nominal RESI drawing at four locations. All 114 connections are complete. The [T05-B heat maps](engineering/whole-amp/return-carrier/heat-b.html) use the previous pads. Compare the [resistor limits](engineering/whole-amp/revision-b/control-ratings/index.html). Review the [separate Power diode branches](engineering/whole-amp/revision-b-layout/can-offset/index.html) as a trial only. Keep purchase, fabrication, hookup and power on hold.

**Heat flow and local controls · December 26, 2026.** Trace [the four T05-A layers](engineering/whole-amp/return-carrier/heat.html#map) and check [the C29 and C30 drawing](engineering/whole-amp/revision-b-layout/can-room/index.html). The T05-A pad reaches 84.43 °C under the restricted stress assumptions. The [revised 36 ms averaged trial](engineering/whole-amp/revision-b/driven.html#held-updated) keeps 61.82 mV above zero margin. [The stronger pulls](engineering/whole-amp/revision-b/control-margin/index.html) still fail the combined 100 pF and +5 µA case. Keep purchase, hookup and power on hold.

**Board viewers and short drive · December 26, 2026.** Trace all 30 nets in the [T05-B viewer](engineering/whole-amp/return-carrier/candidate.html). Read [the short switching comparison](engineering/whole-amp/revision-b/driven.html). The six revised cases clear the short level check. The [C29 and C30 controls](engineering/whole-amp/revision-b-layout/reservoir-heat.html) show why both cans need air. C30 reaches 112.21 °C with its pad at 97.68 °C in the restricted 132 V Drive example. Keep connection and power on hold.

**T05-B layout and winding memory · December 26, 2026.** Inspect the [separate T05-B project](engineering/whole-amp/return-carrier/revision-b/board/T05_Return.kicad_pro) and [two extra controls](engineering/whole-amp/revision-b/control-loss/index.html). KiCad checked all 114 connections and all five sheets. Keep T05-A as the reference. The 50 µs and 150 pF control cases fail. The [third 220 V opening](engineering/whole-amp/revision-b/repeat-limit.html) at 800 ms exceeds the limit. Keep the latch, order, connection and power holds.

**Held return and copper · December 26, 2026.** Read [the 36 ms comparison](engineering/whole-amp/revision-b/held-level.html) and [the fitted 784.0 pF proposal](engineering/whole-amp/revision-b/return-duration/index.html#final). The original upper case misses by 39.86 mV. The selected LC pair retains 74.57 mV in the averaged run. [70 µm outer copper](engineering/whole-amp/return-carrier/pad-heat/foil.html) lowered the local pad-to-edge resistance by 22.7% in the nominal comparison. Maintain the order and power holds.

**T05 native carrier · December 26, 2026.** Open [the separate T05-A project](engineering/whole-amp/return-carrier/board/T05_Return.kicad_pro) and [the five sheets](engineering/whole-amp/return-carrier/evidence/sheet-1.svg). KiCad joined all 110 connections on a 108 × 64 mm board. It found no rule or parity issues. Check [the pad](engineering/whole-amp/return-carrier/pad-heat/index.html), [the controls](engineering/whole-amp/revision-b/bridge-support/index.html) and [the voltage timing](engineering/whole-amp/revision-b/match.html#direct-placement) before choosing parts. This board has no high winding. Keep the owner’s test setup and the three B1 amplifier projects unchanged. Keep the build and power holds.

**Return duration and installed cooling · December 26, 2026.** Keep the 6.5 µH trial open. At 20 kHz the 1,000 pF, 0.7 Ω upper case crosses at cycle 237. Read [the time check](engineering/whole-amp/revision-b/choke-fit.html#time-question), [the 680 nF part screen](engineering/whole-amp/revision-b/filter-cap-parts/index.html) and [the tray contact limits](engineering/whole-amp/revision-b-layout/sink-parts/passive.html). Use the separate [T05 carrier scope](engineering/whole-amp/return-carrier/CONTEXT.md). The three B1 boards and the owner's bench session remain independent.

**Circuit heat, current and jumper decisions · December 26, 2026.** Open the [50 circuit sections](engineering/whole-amp/revision-b-layout/review-heat.html#sheet-study), [additional 35 mA](engineering/whole-amp/revision-b-layout/cooling/step35.html), and [0 Ω link checks](engineering/whole-amp/revision-b-layout/crossings/index.html). Keep 6, 8 and 4 copper layers on Main, Power and Control, and Reverb. Use the original U6 allowance. At +35 mA the minimum positive raw input has 13.38 mV to spare. Restricted cooling misses at 132 V. Keep the [longer T05 check](engineering/whole-amp/revision-b/winding-data.html#time) separate from the 18-cycle results. Hardware, fabrication and power remain on hold.

**Separate the winding readings · December 26, 2026.** Read [the earlier 10 µH winding replay](engineering/whole-amp/revision-b/winding-data.html). Count 12 misses among 108 separate conditions. Both step sizes found the same misses. The full low winding read 0.9 Ω raw. Keep the estimated 0.6 Ω after lead correction separate from readings on individual taps. See [the 6.5 µH pairing trial](engineering/whole-amp/revision-b/carrier-match/index.html) for the later choice. Keep the original U6 allowance and winding limits. No bench, part or board release.

**Part current and pair selection · December 26, 2026.** Open the [revised heat maps](engineering/whole-amp/revision-b-layout/review-heat.html#maps). Compare [the filter legs](engineering/whole-amp/revision-b/match.html#select) at the same four values before ordering any parts. The 180 direct small-signal checks agreed. At 132 V in the expansion cases, U4, U6 and U7 exceed the 97 °C project limit with restricted cooling at every audio level. The four 132 V cases use the same auxiliary load. The [journal](docs/design-journal/chapters/bottom-power-packaging.html#b1-heat-loads) records the first 14 loads. Keep T05, the actual part losses and physical checks open.

**Lead heat and filter loads · December 26, 2026.** Compare [675 Drive lead cases](engineering/whole-amp/revision-b-layout/lead-heat.html#compare). In the weakest case with target cooling, R145 reached 190.97 °C even though the hotter pad fell to 83.99 °C. Keep the case and pad checks separate. See [the speaker load part check](engineering/whole-amp/revision-b-layout/load-parts/index.html). The [6.5 µH return](engineering/whole-amp/revision-b/choke-fit.html#audio) met 54 voltage checks with separate selections. The [10 µH comparison](engineering/whole-amp/revision-b/filter-loss.html#all-legs) missed nine of 108. Keep both off the order list pending tests.

**All three heat maps · December 26, 2026.** Compare [the first 14 electrical loads and both cooling conditions](engineering/whole-amp/revision-b-layout/review-heat.html#maps). The initial 64 heat solutions include two grids and eight lead and mounting trials. At 132 V in Drive, the restricted model puts U4, U6 and U7 over 97 °C. Use target cooling for design. Keep the [25 W speaker fixtures](engineering/whole-amp/revision-b-layout/load-bank.html) at 26 W total or less for Clean. The highest saved Drive window gives 53.66 W. Hold the proposed 54-part load. Use [TI LM7915CT/NOPB](engineering/whole-amp/revision-b/china.html#u7) for U7. The older ST sample stays at zero order. See [the reverb level sweep](engineering/whole-amp/revision-b-layout/wet-band.html). Bench verification remains open.

**Wider Main project · December 26, 2026.** Use the [wider Main project](engineering/whole-amp/revision-b-layout/wide-review/main/Main_B.kicad_pro) and [board](engineering/whole-amp/revision-b-layout/wide-review/main/Main_B.kicad_pcb) with the [revised Power board](engineering/whole-amp/revision-b-layout/power-review/power/PowerControl_B.kicad_pro) and [Reverb](engineering/whole-amp/revision-b-layout/cad/reverb/Reverb_B.kicad_pro) for review. The [0.50 mm offset](engineering/whole-amp/revision-b-layout/fit/vent/centered.html#wide) now clears the two ground windows and capacitor footprint boxes. The closest relay and tone tracks have 0.050 mm clearance reserve. Compare [changed currents](engineering/whole-amp/revision-b-layout/vent-current/index.html), [diode heat](engineering/whole-amp/revision-b-layout/bridge-heat.html), [6.5 µH filter model](engineering/whole-amp/revision-b/choke-fit.html) and the [restart checks](engineering/whole-amp/revision-b/winding-heat.html#timing). Keep physical fit, cooling, insulation and noise open. No power or fabrication.

**Main review and vent fit · December 26, 2026.** Open the [paired Drive project](engineering/whole-amp/revision-b-layout/main-review/main/Main_B.kicad_pro) and [board](engineering/whole-amp/revision-b-layout/main-review/main/Main_B.kicad_pcb). KiCad checked 19 sheets and 59 design files. The [centered openings](engineering/whole-amp/revision-b-layout/fit/vent/centered.html#limits) miss the copper and C14 limits at a trial 0.50 mm radial error. Inspect [C29 and C30 heat](engineering/whole-amp/revision-b-layout/can-heat.html), the [seal side](engineering/whole-amp/revision-b-layout/seal/index.html) and [10 µH filter failures](engineering/whole-amp/revision-b/filter-bins/index.html#chokes). Preserve the original routed boards and hold production and power.

**Power project for review · December 26, 2026.** Open the [project](engineering/whole-amp/revision-b-layout/power-review/power/PowerControl_B.kicad_pro) and [layout](engineering/whole-amp/revision-b-layout/power-review/power/PowerControl_B.kicad_pcb). The 67 design files use the checked clearance geometry, local footprints, metering and existing rules. The native [checks](engineering/whole-amp/revision-b-layout/evidence/power-review.json) show no board violations, missing connections or schematic differences. Four inherited ERC checks are ignored. Verify [can fit and heat](engineering/whole-amp/revision-b-layout/can-parts/index.html), vent path, lead bends and finished insulation before considering adoption. Keep B1 as the control. No fabrication or power.

**Winding heat and Power returns · December 26, 2026.** Compare the [winding trace](engineering/whole-amp/revision-b/winding-heat.html), [ground windows](engineering/whole-amp/revision-b-layout/clearance/index.html#return), [464 supply cases](engineering/whole-amp/revision-b-layout/cooling/full.html), [EL34 pulses](engineering/whole-amp/revision-b-layout/screens/drive.html) and [T05 ripple](engineering/whole-amp/revision-b/return-ripple/index.html). The 220 V high reading crosses 275 mA after the second pulse. Preserve the 264 mA opening check. The Power clearance trial puts C30's hottest pad at 97.95 °C with target cooling and 126.59 °C with restricted cooling at 242 V in Drive. Keep fabrication and power on hold.

**Rectifier heat and shunt choice · December 26, 2026.** Open the [Power board comparison](engineering/whole-amp/revision-b-layout/plug-heat.html#maps), [regulator cooling](engineering/whole-amp/revision-b-layout/cooling/index.html), [return parts](engineering/whole-amp/revision-b/return-parts/index.html) and [local shunt trial](engineering/whole-amp/revision-b/shunt-parts/index.html). With target cooling at 242 V in Drive, the 0.5 mm board peak drops from 105.80 °C to 98.09 °C after widening copper. C30 still reaches 126.79 °C at a pad with restricted cooling. Keep the 264 mA opening check and both hard trips. The calibrated RESI trial still blocks a second start at 400 ms. No board, instrument state or part choice changed.

**Return load and plug space · December 26, 2026.** Read the [T05 choke tests](engineering/whole-amp/revision-b/filter-loss.html), [U6 supply checks](engineering/whole-amp/revision-b-layout/u6/index.html) and [J1109 plug trial](engineering/whole-amp/revision-b-layout/mating/index.html). Changing only the two choke resistances caused opposite 20 kHz misses. The reference lower case needs 66.672 mA from the 59.600 mA return allocation at 15 V. The direct +25 mA case leaves 36.79 mV above the raw positive floor. Keep the extra current provisional. Restricted cooling fails at 132 V on the 120 V tap. The isolated Power layout increases the J1107.1 to C29.2 ground resistance by 1.931 mΩ. Check the heat and internal layer crossings before changing the saved board. No physical test or sign-off.

**EL34 heater wiring · December 26, 2026.** Use the [wire calculator](engineering/whole-amp/revision-b-layout/heater-heat.html#pair) and [pin 4 fault study](engineering/whole-amp/revision-b-layout/screens/pin4.html). The warm 198 V case leaves 17.96 mV over 5.67 V at 20 mΩ. A 0.60 m tinned 1.5 mm² pair exceeds the wiring limit at 80 °C without contacts. Compare 2.5 mm² and check every termination. Keep the separate output heater circuit off J1108. The common screen monitor cannot identify every individual pin 4 fault. Keep independent branch protection open. No installed result.

**Drive, EL34 and reverb heat · December 26, 2026.** Open the [paired resistor comparison](engineering/whole-amp/revision-b-layout/drive-heat.html#maps), [two EL34 heat loads](engineering/whole-amp/revision-b-layout/screens/index.html) and [wet control check](engineering/whole-amp/revision-b-layout/wet-settled.html). On the separate 220 V Drive trial, moving C141 by 1.8 mm cuts the predicted heat from R22 from 29.32 to 19.64 mW. At 70 °C air the hotter cathode body reaches 121.23 °C with nominal leads. With restricted cooling and thin, low-conductivity leads it reaches 199.41 °C. Keep lead properties, local air and adjacent heating open. The three saved B1 boards remain unchanged. Check each EL34 screen feed separately before any release.

**FB-436 · December 26, 2026.** The owner permits up to 30 concurrent agents. Use separate file owners. Keep the shared status, registers and final engineering checks with the integration agent. Keep owner effects-loop tests separate from simulation.

**FB-389 · December 26, 2026.** Use local LoopViz current maps. Calculate copper loss under the stated load. Keep temperature and cooling checks open.

**FB-386 and FB-387 · December 26, 2026.** Use multilayer boards where useful. Check board current paths with [LoopViz](https://github.com/marqueztronics/loopviz) where compatible. Keep the actual current, voltage drop and heating checks separate.

**FB-383 and FB-384 · December 26, 2026.** [Board design has resumed](brain/records/VAL-085-layout-restart.md). Use KiCad computer control for the full electric board set. Assume the output transformer works for design only. Keep the two return filter corrections and the 220 V winding study active. Earlier PCB pauses are historical. No bench work, fabrication, orders or power-up.

**FB-415 · December 26, 2026.** The owner is testing the effects loop. Use [the corrected readings](brain/feedback/events.json) with [the T05 comparison](brain/records/VAL-085-layout-restart.md). Keep measured resistance, loaded gain, phase and temperature separate. Use 0.6 Ω as a low winding trial. The 0.5 Ω model predates this reading.

**Drive heat and K3 · December 26, 2026.** Keep the [two-resistor trial](engineering/whole-amp/revision-b-layout/evidence/split-target-1-325-drive-64.json) separate from B1. At 220 V in Drive, the 1 mm model predicts about 173 °C at the original R22 body and 119 °C at the hotter of two 200 kΩ bodies with added copper. Lead and air conditions remain open. For [K3](engineering/whole-amp/revision-b/k3-pair.html), keep D343 on B1. Test reverse Q2 stress and mechanical release separately. Keep the owner's effects-loop work independent.

**B1 board heat findings · December 26, 2026.** Open the [steady and fault cases](engineering/whole-amp/revision-b-layout/findings.html), [semiconductors](engineering/whole-amp/revision-b-layout/devices.html) and [separate loss trials](engineering/whole-amp/revision-b-layout/loss-tests.html). Keep SK624 on U4 and SK426 on U5 through U7. At 70 °C air the target model kept all 464 regulator cases below 97 °C. Restricted cooling missed in 48 expansion cases at 132 V. U630 has no ambient margin. Keep positive discharge interruption. One held branch puts 13.03 W in a 10 W resistor. The insertion-only Main copper trial matched its recorded KiCad board and reduced the fine-grid Main peak from 103.34 to 92.40 °C at 220 V. Keep saved B1 unchanged. Do not release fabrication or apply power.

**T05 winding heat and trim · December 26, 2026.** See the [warm filter trials](engineering/whole-amp/revision-b/filter-hot.html#sensitivity) and [wiper travel](engineering/whole-amp/revision-b/filter-hot.html#travel). Keep R909 and RV901 at 5.76 kΩ and 5 kΩ for B1. The 7.50 kΩ and 1 kΩ comparison misses both ends of the earlier 19 to 21 dB adjustment range. The first timing trials at 0.6 Ω missed five of six shifted-resistance checks. Keep the loose transformer checks separate from installed signal levels. Do not change the owner's test setup.

**B1 heat maps · December 26, 2026.** Use the [B1 heat viewer](engineering/whole-amp/revision-b-layout/flow.html). It covers 50 circuit sheets, 430 positions and 264 path tests. At 220 V, Clean, light auxiliary load and 70 °C air, the three boards account for 7.443 W. The high auxiliary load raises this estimate to 14.098 W. R22 needs heat spreading. Compare the separate lead and copper trials before changing Main. Restricting cooling takes U4 above the internal 97 °C target. Do not equate a pad temperature to a component core or a room temperature. Hold fabrication and power.

**B1 thermal transfer · December 26, 2026.** Use the [heat calculation and pad pairs](engineering/whole-amp/revision-b-layout/thermal-method.html#transfer) to check any of the 430 modeled source positions. See the [effects return heat and gain comparison](engineering/whole-amp/revision-b/filter-hot.html). The 1,000 pF winding example cleared 20 kHz by only 54.47 mV with the revised 1,651 pF and 863 pF pair at a 0.6 Ω low winding. Do not use that trial to populate the board. The physical transformers, their temperature rise and mounted cooling remain open.

**B1 desk references · December 26, 2026.** Use the [installed parts and plugs](engineering/whole-amp/revision-b-layout/parts.html), [tray fit](engineering/whole-amp/revision-b-layout/fit.html), [loose transformer readings](engineering/whole-amp/revision-b/loose.html#reported), [fixed-resistance filter studies](engineering/whole-amp/revision-b/filter-pairs.html) and [220 V protection comparison](engineering/whole-amp/revision-b/repeat-check.html). Keep the measured load separate from the terminal voltages predicted by the model. Keep lead errors, gain, phase, thermal rise and the plug path open.

**Board restart progress · December 26, 2026.** Overall build plan 4/18 signed off. Use the [B1 board viewer](engineering/whole-amp/revision-b-layout/index.html) for all three KiCad projects. Routed 803/803 connections. All 61 assigned copper paths met the resistance budget. Reverb passed 21/21 return comparisons. Use the 260 net maps as path tests. FB-392 covers heat at every circuit. Keep the output transformer assumption separate from the T05 return transformer. The earlier retuned filter checks passed 16/16 with fixed resistance. The new +60 K winding trial misses the low 20 kHz limit with 164 Ω, 0.5 Ω and no added shunt. Both 220 V repeats at 400 ms tripped late at high sensor gain. The 4 s comparison stayed below both thresholds at 220 V. J1109 side entry, filter drift, winding protection, heat and test evidence remain open. Hold orders, fabrication and power.

**FB-381 and FB-382 · December 25, 2026.** The [matched winding trials](engineering/whole-amp/revision-b/winding-gain.html#filter) rule out choosing the return filter from 1 kHz gain alone. The [finer overload](engineering/whole-amp/revision-b/surge.html#resolution) crossed at 220 V during recovery. Keep the hardware decision open. Check [recovery coverage](engineering/whole-amp/revision-b/winding.html#coverage). Start T05 with the [transformer worksheet](engineering/whole-amp/revision-b/loose.html). Keep all sourcing in China. Keep power and PCB work on hold.

**Rigol CH2 to Siglent CH2 · FB-380, December 25, 2026.** [20-pass comparison](engineering/scope-link/evidence/2026-12-25-ch2-to-ch2/index.html). With Siglent CH2 fixed, Rigol CH2 averaged −0.0678 dB and −0.0652 dB in two sets of five. The ten-pass means were −0.0665 dB on Rigol CH2 and −0.0789 dB on Rigol CH1. Compare 100 Hz with 1 kHz at 50 mV/div and 5 ms/div. Excluded two attempts. One clipped at 1 kHz and the other lost the 80 Hz signal. The causes remain open. Both outputs read off at the end. No amplifier sign-off.

**Siglent CH2 comparison · FB-371, FB-373 and FB-374, December 25, 2026.** [15-pass comparison](engineering/scope-link/evidence/2026-12-25-siglent-ch2/index.html). Rigol CH1 stayed fixed. At 100 Hz relative to 1 kHz, the mean was −0.1489 dB for the last five Siglent CH1 passes. Siglent CH2 averaged −0.0761 dB on passes 1–5 and −0.0818 dB on passes 6–10. All three sets used DC coupling, 50 mV/div and 5 ms/div for this comparison. Pass 7 started 18.32 minutes after pass 6 shut down. Both Rigol outputs read off after every complete pass. The interruption remains unexplained. No amplifier sign-off.

**China sourcing · FB-372, December 25, 2026.** Apply the [China sourcing requirement](brain/records/DEC-023-china-sourcing.md) to every part in the [one-amplifier list](engineering/whole-amp/revision-b/one.html). Keep overseas quotes for comparison only. Verify the seller and delivery to Shanghai. No orders released.

**Rigol CH1 return · FB-370, December 25, 2026.** [Ten-pass comparison](engineering/scope-link/evidence/2026-12-25-ch1-return/index.html). At 100 Hz relative to 1 kHz, the five CH1 passes averaged −0.1489 dB. The last five CH2 passes averaged −0.1249 dB. The difference was −0.0240 dB at 50 mV/div and +0.0237 dB at 100 mV/div. Both used 5 ms/div and DC coupling. Both outputs read off after every pass. Keep the vertical range fixed for the next comparison. The cause remains open. No amplifier sign-off.

**Rigol CH2 after the wait · FB-369, December 25, 2026.** [All 15 measurements](engineering/scope-link/evidence/2026-12-25-ch2-recheck/index.html). Pass 10 measured −0.1221 dB at 100 Hz relative to 1 kHz. The next five averaged −0.1249 dB with a spread of 0.0063 dB. Both outputs read off after every pass. No temperature was measured. The cause remains open. No amplifier sign-off.

**FB-363 · December 25, 2026.** [Revision B desk work](engineering/whole-amp/revision-b/index.html) follows the four video checks. PCB layout remains on hold. The two uninterrupted 220 V overload runs straddle 275 mA. Keep the continuous record and check recovery coverage. No prototype sign-off changed.

**Rigol CH2 time trend · FB-368, December 25, 2026.** [Ten-pass plot and measurements](engineering/scope-link/evidence/2026-12-25-ch2-trend/index.html). Pass 1 measured −0.0489 dB at 100 Hz relative to 1 kHz. Pass 10 measured −0.1221 dB. The slope changed from −0.003139 dB/min on passes 1–5 to −0.001001 dB/min on passes 6–10. Both outputs read off after every pass. Check for stable readings before comparing ports. The cause remains open. No amplifier sign-off.

**Rigol CH2 into Siglent CH1 · FB-362, December 25, 2026.** [Five 100 Hz checks](engineering/scope-link/evidence/2026-12-25-rigol-ch2/index.html). The mean at 50 mV/div and 5 ms/div was −0.0673 dB relative to 1 kHz. The first and last values were −0.0489 dB and −0.0854 dB. The earlier CH1 check gave −0.1365 dB. Both outputs read off after each pass. Repeat the port comparison once readings stabilize. The cause remains open. No amplifier sign-off.

**FB-364 and FB-365 · December 25, 2026.** [Four videos reviewed first](engineering/circuit-workflow/mselectronic.html). Check probe loading, both K3 paths, stage gain and sample quality. [Source evidence](sources/mselectronic/manifest.json). Keep PCB work paused.

**100 Hz check · FB-361, 23 December 2026.** [Range comparison](engineering/scope-link/evidence/2026-12-23-dip/index.html). The original CH1 path showed −0.1365 dB at 100 Hz relative to 1 kHz. At 100 mV/div it showed −0.1681 dB. Back at 50 mV/div it showed −0.1376 dB. With 10 ms/div it showed −0.1333 dB. The range affected the result. The shared dip remains unexplained. Both Rigol outputs were verified OFF. The Siglent returned to 25 ms/div and 50 mV/div. No connector inspection or cable swap was reported. Next, change one cable or port at a time while outputs are off.

**Scope Link 1.1 (20) · FB-353–360, 23 December 2026.** [Four sweeps and comparison](engineering/scope-link/evidence/2026-12-23-repeats/index.html) · [Menu and instrument displays](engineering/scope-link/setup.html#repeats). Four sets of 31 points passed the measurement audit. The 100 Hz means ranged from 196 to 200 mVpp. Their average matched the prior 198 mVpp. After run 2, Rigol CH1 stayed on. The Mac sent OFF again and verified both channels off at 14:09:11 UTC. Builds 19 and 20 added bounded OFF retries and checks for stale screens. Runs 3 and 4 shut down automatically. Both outputs were off at the end. Six other attempts remain excluded. The owner turned the Siglent screen saver off. The Mac confirmed Off. The Rigol accepted SYST:LANG ENGLISH. Confirm the Rigol Svr setting at the instrument. No amplifier or T05 sign-off changed.

**Direct audio sweep · FB-351 and FB-352, 23 December 2026, 13:07–13:12 UTC.** [Chart and evidence](engineering/scope-link/setup.html#sweep). The direct BNC sweep recorded all 31 points. One screen read recovered on retry. At 100 Hz, 198 mVpp was 0.26 dB below the 204 mVpp at 1 kHz. Raw AC RMS gave a 0.13 dB dip. Both Rigol outputs read OFF. DISPLAY ON passed an error check. SYST:LOC was sent last. Check the physical LCD after idle time. Keep this record separate from amplifier and T05 checks.

**Rigol CH1 loopback · 23 December 2026, 12:29 UTC.** [Scope Link measurements](engineering/scope-link/setup.html#loopback). The direct BNC test passed. At 1 kHz and 200 mVpp, the Siglent displayed 206, 202 and 204 mVpp at 1.00 kHz. Mean 204 mVpp. The first raw frame looked like the baseline and was excluded. Confirm a fresh trace before evaluating a step. Automation switched off the Rigol and a new query confirmed both channels off. Live resumed. The Instek was excluded. The physical supply switch test, Mable T05 and instrument calibration remain separate.

**Whole-amplifier review · FB-345, 23 December 2026.** Read the [review](engineering/whole-amp/design-review/index.html), [all 18 task findings](engineering/whole-amp/design-review/index.html#tasks) and [evidence record](brain/records/VAL-082-whole-amp-review.md). T01 to T04 retain their earlier approvals. T05 remains active. Start with the [loose Mable check](engineering/whole-amp/design-review/index.html#bench). Keep the amplifier disconnected and PCB work paused.

**Before layout.** Confirm the one-stage return, winding current and both mute times. The four ±5% timing pairs missed the 20 kHz stress window. The ±2% trial lost its lower margin with drift. Resolve the plate restart circuit, bias and preamp protection, C2 fault at the clean controls, pickup return, panel pinout, screen feeds, screw access and schematic differences. The current three-board count is 200 listed, 19 omitted and 30 held after JR4. The drafts still have 62 wire lands, 171 open items and two PowerControl electrical errors. Reverb lacks a paired schematic. No circuit, PCB or purchase was released.

**Scope Link 1.0 (15) · FB-346–349, 23 December 2026.** The owner has all three instruments. Open [Instruments and automated tests](engineering/scope-link/setup.html#instruments). The Mac ran a [three-instrument loop](engineering/scope-link/evidence/2026-12-23-usb/readings.jsonl). The Instek later stopped responding to identification. REMOTE restored communication. A [new monitor run](engineering/scope-link/evidence/2026-12-23-recheck/readings.jsonl) and a three-reading run in the window completed. Automatic polling and return to Live were verified. The Instek reported 5.000 V and 32.000 V settings and zero meter readings. Both Rigol channels and the Instek master reported OFF. No setpoint or output changes were sent. The Drive sequence passed 10 simulated cases. The later direct loopback checks Rigol CH1. Physical supply switching remains open. Before a powered run, specify the circuit, load, both rail limits and fixed CH3 use. Keep T05 separate.

**Six lessons · FB-344, 22 December 2026.** Keep PCB work paused. At restart, follow the [coupling checks](engineering/whole-amp/three-board-layout/layout.html#fb344) in addition to the current-loop check. Trace the 4 Ω feedback tap to R31 before S3. Compare each winding, load, phase and return with the actual harness. The [source review](engineering/circuit-workflow/six-lessons.html) and both skill copies are current.

**T05 remains open.** Use the [Mable one-probe procedure](engineering/whole-amp/simulation/signal-checks/index.html#bench) to record input, output and repeat input. Keep gain and drift separate from phase. Use the [sample planner](engineering/whole-amp/simulation/signal-checks/index.html#plan) and [simulation results](engineering/whole-amp/simulation/signal-checks/results/summary.json) for calibrated recordings and model comparisons. No physical reading or schematic change was made. [Review record](brain/records/VAL-081-scher-six.md)

**PCB restart · FB-342 and FB-343, 22 December 2026.** Keep placement and routing on hold. At restart, load [tube-amp-design-skill](engineering/circuit-workflow/tube-amp-design-skill/SKILL.md) and follow the [three-board current-loop check](engineering/whole-amp/three-board-layout/layout.html#fb342). The [Scher review](engineering/circuit-workflow/radiation-review.html) explains the risk to the spring pickup and the K3 release circuit change since the boards were frozen. The first Mable gain check remains open.

**Alibaba 1688 bench cables · FB-341, 18 December 2026.** The owner reports buying the cables for the Rigol DG1022 and GW Instek GPD-3303S. The cart task is closed. Delivery is pending.

**On arrival**, count the leads against the [shopping list](brain/catalog/FEEDBACK.md#fb-340--add-the-rigol-and-instek-leads-to-the-alibaba-cart). Check the jumper lengths first. The cart showed 50 cm jumpers and the list called for 15 cm. Check for both 1 m and 1.5 m USB leads. Confirm the 1 m length of the BNC hook and RG58 leads. Check the 18 AWG banana-to-clip leads for silicone insulation. Count any C13 mains cords separately.

**Earlier cart check · FB-340.** The cart showed two 1 m BNC clip leads, two BNC hook leads, two 50 Ω RG58 BNC cables, three red and three black banana-to-clip leads, one red and black banana-to-hook pair, two jumpers and two 1 m USB cables. This chat added two 1.5 m USB cables. The final order contents remain unverified.

**Scope Link 0.8 · FB-339, 18 December 2026.** Open [Tests](engineering/scope-link/setup.html#tests). Start with the disconnected MATR0206. Enter B–P1 and B–P2 in ohms. Use the lower-resistance end only if the readings are distinct. The signed Mac app displays nine pages. It keeps one draft and exports a report with up to three selected USB frames. Offline checks passed for gain, input drift, storage, frame preservation and panel actions. All nine installed pages opened. No test signal was applied. The first physical gain result and the powered sweep remain open. Use the DT9205A for continuity. Verify meter AC accuracy at 100 mV and about 1.6 V RMS at 1 kHz before using it for reference gain. The [equipment plan](docs/engineering-reader/test-equipment.html) separates tank impedance from transformer gain.

**Mable parts on hand · FB-338, 18 December 2026.** The owner reports a 2.7 nF capacitor and a 0.5 W ±1% film resistor kit. Check the [disconnected load](engineering/component-selection/current-build/1608a-bench-parts.html#load-on-hand). Confirm the capacitor markings. The [powered load ratings](engineering/component-selection/current-build/1608a-bench-parts.html#powered-mixer-load) remain unverified for these parts.

**Part ratings (FB-336, FB-337, 17 December 2026).** Read the ratings above the [first check](engineering/component-selection/current-build/1608a-bench-parts.html#one-probe) and [powered load](engineering/component-selection/current-build/1608a-bench-parts.html#powered-mixer-load). The drawings and electrical selections are unchanged. The [purchase list](engineering/component-selection/current-build/current-buy-list.html#board) uses exact part numbers for ratings. Check the fitted markings before testing. No hardware result or prototype sign-off changed.

**Bench cable suppliers (FB-335, 17 December 2026).** [Two-shop order list](engineering/component-selection/current-build/1608a-bench-parts.html#cable-sellers). ETA links to six test leads. The Shanghai UGREEN shop lists USB and mains cords. The jumper is 1 m. This was a supplier comparison. See FB-341 for the later purchase.

**Bench cables (FB-334, 17 December 2026).** [Cable list and rear BNC functions](engineering/component-selection/current-build/1608a-bench-parts.html#bench-cables) for the pictured DG1022 and GPD-3303S. Check included leads. Use the existing one-probe Mable setup with the battery source. The optional sync cable runs from the Rigol Sync Out to the Siglent EXT TRIG. No new equipment receipt or test result was reported.

**Prototype sign-off · 14 December 2026 (FB-332, FB-333).** [T01–T04 are signed off](plans/renegade-working-prototype/tasks.md#ordered-queue). T04 closed on 1 December. T05 covers the effects SEND/RETURN. The owner has received the Mable MATR0206. With the transformer disconnected, identify its terminals and measure B–P1 and B–P2. Record its [loaded gain at 1 kHz](engineering/component-selection/current-build/1608a-bench-parts.html#mable-readings) with the [one-probe setup](engineering/component-selection/current-build/mable-probe/index.html). This check does not require USB control of the Siglent. Check [both mute switches](docs/engineering-reader/prototype-checks.html#ready-loss) separately. Review the return response, overload and protection results against T05 before sign-off.

**USB supply for the low-voltage bench (FB-331, 14 December 2026).** [Check each load, the SPD3303X-E and the seller draft](engineering/component-selection/current-build/1608a-bench-parts.html#spd3303xe). Two isolated adjustable channels cover the split audio test. Run the 24 V controls separately or supply them independently. The X-E has 10 mA steps. Verify low-current protection and measurement separately. Prefer a working GPD-3303S near the lower asking price. No purchase limit or new seller message has been approved. The 24 V, 5 A adapter belongs to the proposed matcher. Keep the preamp supply separate.

**Standalone tube preamp (FB-330, 14 December 2026).** [Compare a tube tester, a separate supply and the amplifier supply](engineering/component-selection/current-build/1608a-bench-parts.html#preamp-supply). Defer a second high-voltage supply if testing can wait for the complete amplifier. For an earlier test, price a protected two-output fixture. Confirm whether V4 is included. Verify continuous heater isolation, cold start, fault protection and remote control. The local prices cover parts only.

**Lower-cost supply check (FB-329, 14 December 2026).** [Compare the lower-priced units](engineering/component-selection/current-build/1608a-bench-parts.html#supply-value). Drop the suggested ¥1,700 search target. Confirm the suffix, control shafts and USB readback on the ¥450 GW Instek before considering a higher price. A single KA3005P covers the filter alone. The proposed matcher can use a separate adapter. No supply has passed a bench test here. The [starred ¥800 IV-3006T-2](engineering/component-selection/current-build/1608a-bench-parts.html#ivy-offer) has rear data ports and a 5 V third channel on its panel. Confirm how many units the price covers. The photos show no operating tests.

**Bench supply count (FB-327, 14 December 2026).** [Count the outputs used in each test](engineering/component-selection/current-build/1608a-bench-parts.html#supply-count). One programmable low-voltage instrument covers the planned board work. For simultaneous ±15 V and 24 V, check the IVYTECH IV3006T-3 and Matrix MPS-3054A. Check split operation and remote control on the actual unit. For separate tests, look for the Korad KA3305P. Keep the mixed-voltage chassis and separate preamp fixture on hold.

**Online supply comparison (FB-321, FB-324 and FB-325, 14 December 2026).** Keep the ITECH IT-N6332B and Siglent SPD4306X as [alternatives with China price references](engineering/component-selection/current-build/1608a-bench-parts.html#supply-targets). The [B&K 9185B and Kikusui PMX models](engineering/component-selection/current-build/1608a-bench-parts.html#hv-targets) remain research options for a separate preamp fixture. No new seller contact, order or test.

**High-voltage equipment (FB-325, 14 December 2026).** [Separate the amplifier, preamp fixture and matcher](engineering/component-selection/current-build/1608a-bench-parts.html#high-voltage-supply). Defer a separate high-voltage bench supply. Retain the designed T1 circuit for full-system tests. The proposed tube matcher takes 24 V at up to the 5 A adapter rating. If the same supply must cover that input in a separate test, look for a KA3305P or equivalent. No high-voltage fixture has been released.

**One programmable bench supply (FB-324, 14 December 2026).** Check the [load requirements and saved listings](engineering/component-selection/current-build/1608a-bench-parts.html#supply-fit). Prioritize two isolated adjustable outputs for ±15 V and a separate 24 V test. To run all three rails at once, use the planned 24 V source or a supply with a third isolated output rated for 24 V at the required current. The saved ¥200 KA6003P and ¥688 S-1800-310 do not meet the full requirement. Hold the earlier single-output enquiries. Check available dual-output listings, the exact suffix and USB load test. No purchase.

**PCB work is on hold.** All 43 course recordings have been transcribed. Keep placement and routing paused after the [tube fundamentals review](engineering/circuit-workflow/fundamentals-build-review.html). This takes precedence over earlier routing tasks.

**Home bench (FB-260, FB-279).** The owner builds and tests at home in Shanghai. A Mac, DT9205A and Siglent SDS1062CM are on hand. On 11 December the owner identified the P6100 probe, marked 100 MHz, 150 V at 1X and 300 V at 10X (FB-280). The English display and CH1 signal presence are confirmed. The owner confirms DC coupling and both 10X settings. Check the [P6100 trimmer condition](engineering/scope-link/setup.html#probe-condition) before further adjustment (FB-286). CH2 is open. [CH1 bench check](engineering/scope-link/setup.html#ch1-observation) (FB-284). [Scope record](engineering/component-selection/current-build/current-buy-list.html#siglent-seller). Plan each test around home equipment. The owner handles used listings. The owner has alligator clips (FB-294). Check whether they have insulated leads before the loose Mable test. Skip additional clips.

**Scope Link (FB-288–291, FB-293, FB-295, FB-298, FB-301, FB-303, 12 December).** Version 0.7 keeps [Fast CH1](engineering/scope-link/setup.html#fast) selected while reading the [actual menu](engineering/scope-link/setup.html#remote). The direct session measured 12.0 updates/s with the strip closed and 12.1 open. USB menu reads pause the trace. Compare the physical page before repeating an unconfirmed action. All five F keys and both Universal directions produced expected effects on specific pages. See the [43-control reference](engineering/scope-link/setup.html#panel-reference) and [review plan](plans/scope-link-fast-controls/final.md). Check CH2 with the built-in signal before relying on its readings. Help, Print, position push and power remain physical controls.

**Signal source (FB-315, 13 December 2026).** The owner reported buying the [Rigol DG1022](engineering/component-selection/current-build/1608a-bench-parts.html#xianyu-shortlist) listed at ¥320 shipped. Delivery, both outputs and USB control remain unverified. The seller accepts a return for a fault. Check the rear USB port on receipt.

**Bench controls (FB-316–317, 13 December 2026).** Keep the [complete Pi kit](engineering/component-selection/current-build/1608a-bench-parts.html#pi-bridge) within ¥200. Check the Pi 3 Model B+ first. Reserve one USB port each for the scope, generator and [computer-controlled DC supply](engineering/component-selection/current-build/1608a-bench-parts.html#bench-supply). Price the bench supply separately. The loose transformer test needs no DC supply. One current-limited 15 V output covers the filter. Two isolated adjustable outputs rated for series operation can cover the later ±15 V checks. Verify remote control and readback on the exact unit. No Pi or supply order, delivery or wireless test was reported.

**Used equipment search (FB-321, 13 December 2026).** Use the buying-used skill to check model specifications and local prices before searching Xianyu. See the [display and control comparison](engineering/component-selection/current-build/1608a-bench-parts.html#supply-display). Saved the ¥215 FNIRSI DPS-150 and ¥195 GW Instek PSP-405 in Xianyu. Check the FNIRSI adapter cost and the GW Instek serial link. The ¥399 OWON video and title may refer to different models. Confirm the rear port. No additional purchase was made.

**Xianyu enquiries (FB-318–320, 13 December 2026).** Saved both KA3005P listings. The ¥229 seller states no returns. The ¥280 seller says SF Express freight is extra. He can test the supply but is unsure how to run the requested test. USB operation and return terms for his unit remain open. Both [approved messages](engineering/component-selection/current-build/1608a-bench-parts.html#bench-enquiries) appear in Xianyu. The ¥186 Pi 3B+ seller sent an automatic reply. No complete Pi kit at ¥200 or less was confirmed. Check for replies before further contact.

**Resistor kit (FB-326).** The [mainland 立创商城 check](engineering/component-selection/current-build/1608a-bench-parts.html#szlcsc-assortment) found individual 0.5 W ±1% metal-film packs with leads. A boxed kit remains unverified. The optional [15-value assortment](engineering/component-selection/current-build/szlcsc-leaded-assortment.csv) includes C119444. Recheck 4.7 kΩ stock before ordering. No purchase.

**Load parts (FB-322–323, FB-328).** The owner reported [¥17 for the 2.7 nF load capacitor](engineering/component-selection/current-build/1608a-bench-parts.html#load-cap-cost). The exact part and delivery remain unconfirmed. The first loose test also needs two [100 kΩ resistors](engineering/component-selection/current-build/1608a-bench-parts.html#load-order). WeChat flagged Yageo C173137. The CCO C119444 pack is an alternative. Resistor purchase remains open.

**T05 same-signal sine check · FB-434, December 26, 2026.** [Both runs and scope screens](engineering/scope-link/evidence/2026-12-26-probes/sine.html). The Rigol supplied a 1 kHz sine at 200 mV peak to peak, High Z, zero offset. CH2 read 2.25% above CH1 with full bandwidth and 2.20% above CH1 with both limits on. Keep both limits on. Both Rigol outputs read OFF after each run. Keep the 49.7 kΩ resistor pair and C4 for the separate load trial. No amplifier, transformer gain or calibration result.

**T05 probe pair · FB-432, December 26, 2026.** [Compare the two 10× probes](engineering/scope-link/evidence/2026-12-26-probes/pair.html). The 1 kHz edges lined up on the display. CH1 measured 3.04 V between flat levels. CH2 measured 3.12 V. CH2 read about 2.6% higher. Leave the trimmers alone. Check the same sine signal on both paths at the intended test settings before using a two-channel voltage ratio. No transformer gain reading yet.

**T05 probe 2 after trim · FB-431, December 26, 2026.** [First display](engineering/scope-link/evidence/2026-12-26-probes/ch2-after-trim.png) · [Repeat](engineering/scope-link/evidence/2026-12-26-probes/ch2-after-trim-repeat.png). Flat plateaus on both 1 kHz captures. Both probes pass individual visual compensation. Leave the trimmers alone. Check both probes on the same signal next. Paired subtraction, calibration and transformer gain remain open.

**T05 probe 2 · FB-430, December 26, 2026.** [CH2 settings](engineering/scope-link/evidence/2026-12-26-probes/ch2-vertical.png) · [Settled trace](engineering/scope-link/evidence/2026-12-26-probes/ch2-before-trim.png) · [Repeat](engineering/scope-link/evidence/2026-12-26-probes/ch2-before-trim-repeat.png). With CH2 at 10×, DC, 1 V/div and 250 µs/div, the rising edge trigger locked at 1.68 V. Both 1 kHz frames show overshoot. Keep the CH1 trim unchanged. Adjust probe 2 and recheck it.

**T05 probe 1 · FB-429, December 26, 2026.** [After trim](engineering/scope-link/evidence/2026-12-26-probes/ch1-after-trim.png) and [repeat](engineering/scope-link/evidence/2026-12-26-probes/ch1-after-trim-repeat.png). Both CH1 captures showed flat plateaus with the earlier overshoot gone. Visual compensation passed at 1 kHz. Keep probe 1 on CH1. Check probe 2 on CH2 next. No amplifier milestone changed.

**T05 probe setup · FB-428, December 26, 2026.** [CH1 before trim](engineering/scope-link/evidence/2026-12-26-probes/ch1-before-trim.png) · [record](engineering/scope-link/evidence/2026-12-26-probes/CONTEXT.md). The Scope Link USB driver changed the CH1 menu from 1× to 10×. The 1 kHz waveform at 1 V/div and 250 µs/div with DC coupling showed overshoot. Check the physical trim on the built-in source. No generator or supply commands sent.

**T05 meter check · FB-400, December 26, 2026.** The DT9205A battery warning cleared with a new battery (FB-388, FB-393). The early short check showed `.000`. Clip attempts displayed `1` across B–P1 and P1–P2 (FB-393 and FB-394). No usable winding reading came from the clips.

The owner used standard pointed probes with right-angle banana plugs for the numeric readings. On the instructed 2 kΩ range, B–P1 displayed `.164` (164 Ω, FB-396), B–P2 `.166` (166 Ω, FB-397) and P1–P2 `.331` (331 Ω, FB-398). The sum of the halves is 330 Ω. The full winding shows continuity. Check repeatability and meter error before selecting an end.

**T05 contact check · FB-401 and FB-402.** The owner got readings only by pressing a probe between a pin and the plastic bobbin. No reliable contact at the soldered ends. Cause unknown. Treat the winding readings as provisional. Stop probing the gap. The owner confirmed metal contact (FB-403). The [terminal photo](engineering/component-selection/evidence/mable-2026-12-26-terminals.jpg) shows P1, SG1, B+, SG2 and P2 in order from the left. B+ is the center tap. On 200 Ω the pointed probes across the rounded end of P1 alone gave `1` (FB-404). On the exposed metal above the solder on P1 alone, the tips read `00.6` on 200 Ω (FB-405). Both checks bypass the winding. The reply to the B+ check gave `1` on the soldered end and 0.4 Ω on the upper flat (FB-406, terminal inferred from prompt). On the 200 Ω range, B+ to P1 read 164.1–164.2 Ω (FB-407). The span was 164.2 Ω − 164.1 Ω = 0.1 Ω, one count. Keep the raw values. B+ to P2 measured 166.9 Ω on 200 Ω (FB-408). Adding 164.1–164.2 Ω gives 331.0–331.1 Ω, consistent with 331 Ω measured end to end on 2 kΩ. P2 reads 2.7–2.8 Ω higher than P1. Keep the raw readings pending error limits. The owner suggested soldering short leads for the Rigol test (FB-409). Use stable contacts and measure the input at 8 and 0 under load to account for source and lead voltage drop. No soldering reported. The 0 to 8 Ω test displayed “00.9” on 200 Ω (FB-410). Subtracting the shorted tip reading gives 0.9 Ω − 0.3 Ω = 0.6 Ω estimated DC resistance. Contact and meter errors remain. On 0 to 4 Ω the owner saw “00.6” to “00.7”, usually “00.6” (FB-411). Subtracting 0.3 Ω from both endpoints gives about 0.3–0.4 Ω. Keep the raw range. The owner withdrew “00.5” (FB-413 supersedes FB-412). Exclude that value, its derived resistance and the sum of the sections. The 0 to B+ check on 20 MΩ displayed “1”. No DC path detected on this range. Probe contact and rated insulation remain unverified. The corrected 4 Ω to 8 Ω display was “00.6” on 200 Ω (FB-414). Subtract the 0.3 Ω probe baseline to estimate 0.3 Ω. The two sections total 0.3–0.4 Ω + 0.3 Ω = 0.6–0.7 Ω. This agrees with the 0.6 Ω full winding estimate to one count. Keep the winding selection open pending error limits.

**T05 five-frequency test · FB-486, December 27, 2026.** [Results and paired scope captures](engineering/scope-link/evidence/2026-12-27-mable/five-tones/index.html). The output rose from 2.275 to 11.284 Vpp at 1 kHz. At 1 Vpp source drive, 82 Hz gave 10.955 Vpp and the 20 Hz repeat gave 10.380 Vpp. No 1 dB drop appeared relative to source setting at any frequency. The 20 Hz change was +2.72 dB against the initial reference and +1.16 dB against 500 mVpp. Both outputs are off. To isolate transformer gain, measure the driven winding at matched settings. Full drive remains open.

**T05 loaded output · FB-481, December 27, 2026.** [Output, distortion screen and gain](engineering/scope-link/evidence/2026-12-27-mable/output-levels/index.html). At 1 kHz the loaded P1 to B+ voltage reached 1.442 V RMS at an earlier input of 99.22 mV RMS. Gain changed from 14.57× to 14.53× over a 5 dB increase above the sweep reference. The harmonic estimate depends on vertical range. Keep maximum headroom and transformer THD open. Both generator outputs verified off. The formal loaded ratio still needs a repeat input with uncertainty. Leave full drive on hold.

**T05 input levels · FB-479, December 27, 2026.** [Measurements and scope screens](engineering/scope-link/evidence/2026-12-27-mable/input-levels/index.html). The 1 kHz input reached about 100 mV RMS. Matched raw input levels repeated within 0.16% in the first run. At the same 358 mVpp drive the indicated H2–10 ratio shifted from 1.03% to 0.24% with the scope range. Output distortion and headroom remain open. Both generator outputs are off. Confirm the illustrated P1 and B+ probe positions before measuring the loaded output at matched levels. Keep full drive on hold.

**T05 matched sweep · FB-477, December 27, 2026.** [Paired levels, scope images and gain](engineering/scope-link/evidence/2026-12-27-mable/input-sweep/index.html). The estimated gain was 14.56× at 1 kHz. Relative gain ranged from −0.09 to +0.17 dB through 10 kHz. The 20 kHz estimate of +0.80 dB uses a 7.5-pixel input swing. Both Rigol outputs read OFF at 08:03:19 UTC. This is a 55.6 mV RMS reference. Keep 100 mV RMS acceptance, error bounds, phase and distortion open.

**T05 output sweep · FB-476, December 27, 2026.** [Loaded output results and source screens](engineering/scope-link/evidence/2026-12-27-mable/output-sweep/index.html). All 33 steps completed. The three 1 kHz readings spanned 0.35%. Both generator outputs read OFF at 07:48:04 UTC. The output at 20 kHz was 0.479 V peak to peak. Keep the low frequencies provisional because of pickup. Confirm the [input setup](engineering/whole-amp/revision-b/mable-input-clips.png) and measure each input before computing gain.

**T05 P1 to B+ · FB-475 and FB-476, December 27, 2026.** The owner confirmed the [output hookup](engineering/whole-amp/revision-b/loose.html#output-hookup). [Eight new fits](engineering/scope-link/evidence/2026-12-27-mable/p1-b-pairs.csv) gave an estimated 2.296 V peak to peak, 0.812 V RMS at 1 kHz. Both outputs read OFF at 07:37:09 UTC. Take the loaded output sweep first and a matched input sweep after one probe change. Do not use the rejected FB-473 result.

**T05 output correction · FB-474, December 27, 2026.** The owner confirmed CH1 stayed on 8 Ω during FB-473. CH2 was on B+. The [recorded 0.847 V RMS](engineering/scope-link/evidence/2026-12-27-mable/CONTEXT.md) was between 8 Ω and B+. Withdraw the 15.2× gain estimate. Both Rigol outputs read OFF at 07:29:18 UTC. The P1 to B+ test and repeat input remain open. Show a drawing with every lead for each setup.

**T05 loaded input · FB-472, December 27, 2026.** The owner confirmed CH2 unplugged. [Four driven traces](engineering/scope-link/evidence/2026-12-27-mable/CONTEXT.md) showed the 1 kHz input at 8 Ω to 0. The display fit gave about 158 mV peak to peak, or 56 mV RMS. Spikes persisted with the generator off. Both outputs read OFF at 07:12:34 UTC. Measure P1 minus B+ with two probes and repeat the input before calculating gain. See the [clip illustration](engineering/whole-amp/revision-b/mable-clip-guide.png).

**T05 input hookup · FB-471, December 27, 2026.** Use the [CH1 input drawing](engineering/whole-amp/revision-b/loose.html#input-hookup). The owner reports the probes and load connected. Exact positions remain unconfirmed. Scope Link `bench read rigol` reported both outputs OFF at 07:00:46.841 UTC. No settings changed. No signal was applied. CH2 can stay unplugged for the input reading. The later P1 to B+ reading needs both probes.

**T05 loose effects return · FB-462, December 27, 2026.** The owner installed the trial load across P1 and B+. [First 1 kHz pilot](engineering/scope-link/evidence/2026-12-27-mable/CONTEXT.md) ran at 200 mV peak to peak, High Z. CH1 ran off screen before and during drive. No usable input reading. Both outputs confirmed off at 00:38:58 UTC. Check the CH1 contact on the red clip at 8 Ω before retrying. No gain result.

**T05 input hookup · FB-446, December 26, 2026.** The owner reports connecting 8 Ω and 0 with the CH2 tip parked. [Rigol state](engineering/scope-link/evidence/2026-12-26-probes/low-side-off.jsonl) showed both outputs off at 10:36:13 UTC. No signal applied. Use [P1 and B+](engineering/component-selection/evidence/mable-2026-12-26-terminals.jpg) for the temporary load trial only. Leave SG1 free between them. The uncertainty intervals for winding selection may overlap. Keep the end choice provisional. No gain approval.

**T05 USB recovery · FB-444 and FB-445, December 26, 2026.** [Scope Link readback](engineering/scope-link/evidence/2026-12-26-probes/usb-recovered.jsonl) confirmed both Rigol channels off at 10:34:44 UTC. The Siglent returned 15,000 CH1 samples and a [display](engineering/scope-link/evidence/2026-12-26-probes/usb-recovered.png). The cause of the temporary loss is unknown. Leave USB wiring in place. Use live reads without asking again about the cables. No transformer signal or gain result.

**T05 photo inspection · FB-443, December 26, 2026.** The [finished load](engineering/component-selection/evidence/mable-2026-12-26-load-soldered.jpg) reads KNSCHA 272J2000V MMKP82. This corrects the typed lettering in FB-419. The [manufacturer marking table](https://pdf.elecfans.com/p/11201134.html) gives 2.7 nF ±5%, 2,000 V. The [low side](engineering/component-selection/evidence/mable-2026-12-26-low-side.jpg) reads 0, 4 Ω and 8 Ω from left to right. No obvious burn marks or bridge in the photo. The clips obscure parts of the joints. The photo cannot confirm capacitance after heating. Both instruments were absent in the initial USB scan. No output commands were sent.

**T05 resistance after soldering · FB-442, December 26, 2026.** The owner reported a steady 49.7 kΩ. This agrees with 49.725 kΩ calculated and 49.7–49.8 kΩ before heating. The resistor contact check is complete. The reason for the steadier display is unknown. Inspect the finished load. Capacitor condition and transformer gain remain open.

**T05 Taobao check · FB-467, December 27, 2026.** The [YIHUA 982-I options](engineering/component-selection/current-build/1608a-bench-parts.html#taobao-982-i) show ¥236 for the C245 standard kit and ¥295 for the three-tip kit with a 4.7K blade. Both are rated 120 W. The mobile listing showed free shipping to Shanghai. The seller’s lower price was for a different station. Copy the direct link when Taobao is available. Keep the transformer test on hold until the leads make reliable contact.

**One-base soldering station · FB-465, December 27, 2026.** The owner prefers the holder and controls in one unit. The [YIHUA 982-I with C245](engineering/component-selection/current-build/1608a-bench-parts.html#yihua-982-i) meets the layout preference and has a 120 W rating. Check the exact 220 V kit and total price. The Tmall listing covers several configurations. No order or new hardware test.

**QUICKO T12-952 · FB-463, December 27, 2026.** The owner plans to solder test leads to the loose transformer tabs. [Taobao recommendation](engineering/component-selection/current-build/1608a-bench-parts.html#t12-952) for the 220 V bench uses the T12-907 handle and T12-D24 chisel. The listing index shows ¥185 promotional and ¥205 regular. Confirm the exact kit and delivered price before buying. No purchase. Keep the input test paused until the leads are secure and the owner is ready. No cause established for the unusable trace.

**Soldering heat loss · FB-447 and FB-448, December 26, 2026.** The owner confirms the iron works. The blade tip loses heat on contact. Compare [tip fit and heat recovery under load](engineering/component-selection/current-build/1608a-bench-parts.html#soldering-station). The FNIRSI DWS-200 F245 is a candidate. No order.

**Bench tool lead · FB-441, December 26, 2026.** The owner is considering a low-cost station. [LCSC Industrial](https://mro.szlcsc.com/) displayed ¥82 for one [Bakon SBK936B](https://item.szlcsc.com/mro/6174143.html), code C5359686. [Bakon](https://www.bakon.cn/pd42926183.html) lists 65 W with adjustable temperature. Old and new versions may ship. Check the mainland 220 V configuration and compatible 2.4 mm chisel tip. Stock, final price, WeChat Pay or Alipay and delivery to Shanghai remain unconfirmed. No order.

**T05 load after soldering · FB-439, December 26, 2026.** The owner clarified that a cigarette torch lighter heated the end and stayed away from the capacitor (FB-440). The 49.7–49.8 kΩ reading was before heating. Visual inspection after heating remains open. Keep the assembly off the transformer. Check the cooled parts and leads. See the [load check](engineering/scope-link/bench/CONTEXT.md).

**T05 assembled load · FB-437, December 26, 2026.** The owner reported 49.7–49.8 kΩ across the assembly on the requested 200 kΩ check. This one-count span includes the calculated 49.725 kΩ. Both resistor paths appear connected. No capacitance or tolerance approval. One count alone gives no reason to solder or repeat the check (FB-438). Secure loose wraps for handling. If the joints change, check once after cooling for a short or open resistor path. Keep the transformer disconnected.

**T05 temporary load assembly · FB-435, December 26, 2026.** [Owner photo](engineering/whole-amp/revision-b/evidence/loose-load-2026-12-26.jpg) shows both resistors wrapped across the capacitor leads. The layout looks parallel. The earlier 49.7 kΩ reading was for the loose resistor pair.

**T05 temporary load · FB-416.** The first loose resistor displayed 99.5 kΩ on 200 kΩ. The indicated difference was (99.5 − 100) / 100 × 100% = −0.5%. The second resistor displayed 99.4 kΩ (FB-417), or 0.6% below nominal. The parallel estimate is (99.5 × 99.4) / (99.5 + 99.4) ≈ 49.725 kΩ. The parallel pair displayed 49.7 kΩ (FB-418), consistent with the predicted value to the displayed precision. A symmetric error limit would need to fit inside the smaller margin of 49.7 − 49.5 = 0.2 kΩ. Acceptance remains open. The owner reported “KNSHCA / 272J2000V / MMKP2” (FB-419). The value code indicates 2,700 pF = 2.7 nF, ±5%, 2,000 V. The [KNSCHA marking table](https://atta.szlcsc.com/upload/public/pdf/source/20220712/55A61ACD492DBA7ADE4DE2E2F536D628.pdf#page=2) shows MMKP82. Exact identity is open. The loose capacitor indicated 2.57 nF on the requested 20 nF range (FB-420). The nominal range is 2.7 nF × (1 ± 0.05) = 2.565–2.835 nF. The lower margin is 2.57 − 2.565 = 0.005 nF. This is half a display count. The empty Cx reading was 0.01 nF (FB-421). If it is a stable additive offset, C1 is 2.57 − 0.01 = 2.56 nF, 0.005 nF below the lower bound. The readings straddle the limit. No tolerance verdict. The owner has 20 resistors and five capacitors. C1 repeated at 2.57 nF (FB-422). Keep it separate. C2 also indicated 2.57 nF (FB-423). These matching indications leave meter accuracy and tolerance unresolved. C3 displayed 2.57–2.58 nF, usually 2.58 nF (FB-424). This span is one count. C4 and C5 each displayed 2.59 nF (FB-425). These tie for closest indication to 2.70 nF. A stable additive offset would give 2.59 − 0.01 = 2.58 nF. Reserve C4 for the low-level fixture and C5 as a spare. Tolerance remains open. The owner reports new scope probes (FB-426). Check probe 1 on CH1 using the Siglent PROBE COMP square wave. Use Scope Link for the Siglent setup (FB-427). The owner handles physical connections. Verify each probe on its own channel. Keep the Rigol and transformer separate from the scope during this check. Keep the Rigol disconnected.

The shorted pointed probes displayed `00.3` on 200 Ω, or 0.3 Ω including tip contact. Earlier `.003` and `.004` displays (FB-400) have no confirmed range. Do not subtract the 200 Ω baseline from the 2 kΩ readings. Group related steps and readings in one message (FB-433). Wait at the next decision point.

**T05 effects return · FB-376, FB-378 and FB-379, December 25, 2026.** The loose Mable MATR0206 comes first. The amplifier and load are unbuilt. Use the Rigol DG1022 as the signal source and the Siglent SDS1062CM for the voltage test. Confirm the terminal labels, clip lead and probes before hookup. Keep 0 and B separate. The owner has a multimeter. The [supplier](engineering/component-selection/current-build/mable-supplier-2026-12-07.json) lists 345 Ω end to end. The [worksheet](engineering/scope-link/setup.html#tests) uses separate B–P1 and B–P2 readings with error limits for loaded winding selection. No valid winding resistance yet. The battery audio diagram below covers a different setup.

**Mable sample (FB-266, FB-292, FB-296, FB-300, FB-333).** The [one-probe drawing](engineering/component-selection/current-build/mable-probe/index.html) shows how to check 8–0, P–B and 8–0 again. Verify the terminal markings. For this drawing, use Scope Link to generate the 1 kHz tone on the MacBook Pro (MacBookPro18,1) running on battery (FB-312). Use the headphone jack. Disconnect the charger, dock, scope USB cable and other wired peripherals. Keep the Siglent earthed and use its front panel. The owner confirmed receipt of one MATR0206 on 14 December. The delivery date, cost and readings remain unrecorded. On 12 December the LCSC guest cart held both packs for the [hand-wired load](engineering/component-selection/current-build/1608a-bench-parts.html#hand-wired-load). Use a 3.5 mm stereo male plug with three screw terminals. Exclude surface-mount parts from this home test order. The owner can source solder and heat-shrink on Pinduoduo (FB-297). Check the load resistance before the [first measurement](engineering/component-selection/current-build/1608a-bench-parts.html#mable-first-test). [USB scope options](engineering/component-selection/current-build/current-buy-list.html#usb-mute-scope).

**Test scope (FB-252).** Start with normal operation. Keep the actual mute closure check because the timing margin is small. Use the extended winding worksheet when its results can change the transformer or filter selection. [Prototype test priorities](plans/renegade-working-prototype/plan.md#which-tests-to-run).

**Board and heat progress · FB-449**

| Progress measure | Complete | Change | Verified count |
|---|---:|---:|---|
| Overall build plan | 22.2% | +0.0 points | 4 of 18 signed off |
| Four switching simulations | 37.5% | +0.7 points | 1080 of 2880 cycles reached |
| Accepted switching runs | 0.0% | +0.0 points | 0 of 4 stored traces verified |
| 220 V winding transients | 57.9% | +0.0 points | 11 of 19 completed |
| Cold-start cases | 50.0% | +0.0 points | 4 of 8 completed |
| Matched capacitor layouts | 100.0% | Baseline | 2 of 2 layouts compared |
| Film board capacitor surface calculations | 100.0% | Baseline | 15552 of 15552 cases evaluated |
| Film board unequal cooling calculations | 100.0% | Baseline | 77760 of 77760 cases evaluated |
| Combined board C29 and C30 heat responses | 100.0% | +0.0 points | 96 of 96 paired responses |
| Film board C29 and C30 heat responses | 100.0% | +1.0 points | 96 of 96 paired responses |
| Short switching references | 100.0% | Baseline | 4 of 4 stored windows reproduced |
| Terminal current replays | 100.0% | +50.0 points | 2 of 2 verified against saved currents |
| Mapped heat grids | 100.0% | Baseline | 864 of 864 face grids read back |
| Installed heat files compared | 100.0% | Baseline | 321 of 321 matched board cases |
| Wider audio feed heat cases | 100.0% | +0.9 points | 107 of 107 matched cases |
| Main signed current formulas | 100.0% | Baseline | 11 of 11 estimates checked on 220 V Clean |
| Main current limits from saved loads | 100.0% | Baseline | 24 of 24 load assignments checked |
| Combined board capacitor surface calculations | 100.0% | Baseline | 15552 of 15552 cases evaluated |
| Combined board unequal cooling calculations | 100.0% | Baseline | 77760 of 77760 cases evaluated |
| T05-H board connections | 100.0% | Baseline | 608 of 608 connected, no DRC or parity findings |
| T05-H plotted land checks | 100.0% | Baseline | 2448 of 2448 copper, mask and paste shapes matched |
| U1B feedback footprints | 100.0% | Baseline | 3 of 3 assigned from two China catalog listings |
| T05-H schematic | 100.0% | Baseline | 20 of 20 sheets, 799 pins, 0 ERC findings |
| T05-E 376 kHz time coverage | 20.8% | +2.8 points | 150 of 720 cycles reached after restart |
| T05-E 424 kHz time coverage | 26.4% | +2.8 points | 190 of 720 cycles reached after restart |
| T05-F 376 kHz time coverage | 20.8% | +2.8 points | 150 of 720 cycles reached after restart |
| T05-F 424 kHz time coverage | 19.4% | +1.4 points | 140 of 720 cycles reached after restart |
| Preamp startup heat comparisons | 100.0% | Baseline | 4 of 4 saved case pairs evaluated |
| T05-G assigned current paths | 100.0% | Baseline | 31 of 31 assigned nets solved |
| T05-G heat maps | 100.0% | Baseline | 16 of 16 layers across two cooling cases |
| T05-G loaded net definitions | 100.0% | Baseline | 31 of 31 current sums balanced |
| Combined board heat cases | 100.0% | +0.0 points | 107 of 107 matched cases |
| Film board heat cases | 100.0% | +0.0 points | 107 of 107 matched cases |
| Direct return heat cases pilot | 100.0% | +0.0 points | 17 of 17 matched cases |
| Wider audio feed current probes | 100.0% | Baseline | 266 of 266 copper paths exported |
| Film board heat maps | 100.0% | Baseline | 48 of 48 load and cooling pairs |
| Power layout heat comparison | 100.0% | Baseline | 85 of 85 saved results matched |
| T05-G saved KiCad files | 100.0% | Baseline | 30 of 30 verified from a fresh copy |
| Video caption review | 100.0% | +0.0 points | 20 of 20 tracks, 9,528 cues |
| Effects-return loss sensitivity | 100.0% | +0.0 points | 8 of 8 checks reproduced, 0 calculation failures |
| T05-G plotted copper, mask and paste | 100.0% | Baseline | 2430 of 2430 matched shapes |
| T05-G native pad locations | 100.0% | Baseline | 798 of 798 matched |
| T05-G tracks and vias | 100.0% | Baseline | 2357 of 2357 matched |
| Wider +15 V trace at 50 mΩ per contact | 100.0% | Baseline | 464 of 464 within 50 mV |
| Original +15 V trace at 50 mΩ per contact | 27.6% | Baseline | 128 of 464 within 50 mV |
| T05-G board connections | 100.0% | +0.7 points | 604 of 604 connected, 0 open, 0 rule findings |
| Added 39 mA supply cases | 100.0% | +7.8 points | 464 of 464 matched cases |
| T05-G LED circuit correction | 100.0% | Baseline | 5 of 5 revised pin connections confirmed |
| T05-G netlist readback | 100.0% | +0.0 points | 793 of 793 matched, 12 intentional opens |
| T05-G component mapping | 100.0% | +0.0 points | 288 of 288 mapped, 793 pin functions |
| T05-G schematic sheets | 100.0% | +0.0 points | 20 of 20 generated, 951 wires |
| T05-G native footprints | 100.0% | +0.0 points | 27 of 27 loaded, 798 numbered pads |
| T05-G initial copper corrections | 90.9% | Baseline | 10 of 11 initial DRC findings cleared |
| T05-G dual-capacitor startup | 100.0% | Baseline | 1536 of 1536 cold starts modeled |
| T05-G initial placement | 100.0% | +55.2 points | 288 of 288 positions assigned |
| Wider audio feed heat cases pilot | 100.0% | +5.9 points | 17 of 17 matched cases |
| T05-G cold-start cases | 100.0% | Baseline | 1536 of 1536 run, peak 125.198 mA |
| T05-G electrical rule checks | 100.0% | Baseline | 20 of 20 sheets clean, no checks ignored |
| T05-G symbol assignments | 100.0% | Baseline | 22 of 22 pin sets matched |
| Control footprint checks | 100.0% | Baseline | 16 of 16 loaded, 621 pads matched |
| T05-G active feed comparisons | 100.0% | Baseline | 20736 of 20736 calculated |
| J2 through VP voltage cases | 100.0% | Baseline | 40 of 40 run, 27 passed, 13 failed |
| China reservoir part listings | 100.0% | Baseline | 15 of 15 read, 4 showed stock |
| 3 A and lower interruption cases | 100.0% | Baseline | 216 of 216 run, 169 passed, 47 failed |
| Stopped current cases | 100.0% | Baseline | 24 of 24 run, 14 passed, 10 failed |
| Winding detector DC cases | 100.0% | Baseline | 4,620 at or above 5 mA, 60 below |
| Wider-feed native verification | 100.0% | Baseline | 26 of 26 sheets, 0 enabled errors and 0 opens |
| Supply meter reader views | 100.0% | Baseline | 2 of 2, 10 equations and 28 links each |
| Low-line connector comparison | 100.0% | Baseline | 11 of 11, 6 valid supply inputs, 5 below 16 V |
| Timer supply cases | 100.0% | +66.7 points | 3 of 3, 2 pass and 1 below 16 V |
| Wider-feed project | 100.0% | Baseline | 59 files, 26 sheets, 0 opens |
| Wider feed refill | 100.0% | Baseline | 1 board, zero rule or parity failures |
| Powered fault logic combinations | 100.0% | Baseline | 4,096 logic combinations checked |
| Wider feed heat grids | 100.0% | Baseline | 3 grids at 2, 1 and 0.5 mm |
| Ground and divider heat trials | 100.0% | +2.9 points | 34 of 34 matched runs |
| Wider +15 V load comparison | 100.0% | Baseline | 464 matched +35 mA cases |
| Wider feed copper comparison | 100.0% | Baseline | 1 changed, 116 identical |
| Wider audio feed pad check | 100.0% | Baseline | 574 pads, 76 vias |
| Local rail loads at +35 mA | 100.0% | Baseline | 464 cases in 336 source circuits |
| Local supply path checks | 100.0% | +25.0 points | 4 groups on direct board |
| J1102 drop calculations | 100.0% | Baseline | 8 runs, 4 with valid raw input |
| Plug trial capacitor heat balance | 100.0% | Baseline | 15,552 matched cases |
| Plug trial unequal capacitor cases | 100.0% | Baseline | 77,760 comparisons |
| C29 and C30 heat responses | 100.0% | +1.0 points | 96 of 96 paired responses |
| Warm protection transients | 54.5% | +9.1 points | 6 verified through 99.040 ms |
| Warm and cold protection transients | 31.6% | +5.3 points | 6 of 19 verified |
| Combined board capacitor pilot | 100.0% | Baseline | 24 loads, target cooling at 1 mm |
| Direct return slot checks | 100.0% | Baseline | 62 pairs across 17 cuts |
| Short return project files | 100.0% | Baseline | 59 of 59 matched |
| Heat calculator controls | 100.0% | Baseline | 56 sources and 38 examples |
| Extra loss comparisons | 100.0% | +25.0 points | 38 trials on 4 grids |
| Direct return trace comparisons | 100.0% | Baseline | 9 of 9 non-ground nets |
| Direct return heat grids | 100.0% | Baseline | 3 of 3 rebuilt |
| Installed heat map pilot | 100.0% | Baseline | 3 boards, 2 faces each |
| Pilot heat flow tiles | 100.0% | Baseline | 1,667 matched tiles |
| Pilot land comparisons | 100.0% | Baseline | 435 parts at 2 grid sizes |
| Direct return pad check | 100.0% | Baseline | 574 of 574 pads |
| Direct U6 input checks | 100.0% | +6.3 points | 48 of 48 runs |
| Direct return KiCad checks | 100.0% | Baseline | rules, connections and parity |
| Return control study | 100.0% | Baseline | 5 reports and 15 tests |
| Ground reroute plane | 100.0% | Baseline | 1 of 1 full plane |
| Wider divider network checks | 100.0% | Baseline | 8 of 8 compared |
| Installed feed control replay | 100.0% | Baseline | 464 of 464 at +35 mA |
| Wider resistor heat grids | 100.0% | Baseline | 3 of 3 rebuilt |
| T05-F feed comparisons | 100.0% | Baseline | 48 groups of 576 rows |
| U6 row 61 input checks | 100.0% | Baseline | 7 runs, 3 below 16 V |
| Ground correction current paths | 100.0% | +71.4 points | 7 of 7 compared |
| Ground correction heat grids | 100.0% | Baseline | 3 of 3 rebuilt |
| Resistor trace changes | 100.0% | Baseline | 17 of 17 cleared KiCad |
| T05-F control current checks | 100.0% | Baseline | 384 driven cases exceed existing allowance |
| Ground return native files | 100.0% | Baseline | 26 sheets and Power board checked |
| Ground correction KiCad checks | 100.0% | Baseline | No violations, opens or schematic mismatches |
| Film map load checks | 100.0% | Baseline | 3,360 assigned and 3,024 unavailable states matched |
| Film board copper maps | 100.0% | Baseline | 436,921 probe cells across three boards |
| Film Power changed paths | 100.0% | +2.8 points | 35 foil paths and the complete ground plane |
| Copper viewer load checks | 100.0% | Baseline | 3,360 assigned and 3,024 unavailable states matched |
| Fixed C9 shunt sweep | 100.0% | Baseline | Cold ratio model at 0.05% error per reading |
| Plug trial board heat cases | 100.0% | +0.9 points | 107 of 107 matched cases |
| Reverb placement heat comparisons | 100.0% | +0.0 points | 25 of 25 placement, grid and cooling cases |
| Revised board heat responses | 100.0% | +0.0 points | 224 of 224 source and cooling cases |
| Filter calibration estimates | 100.0% | Baseline | 5 boards × 512 initial × 256 drift × 2 directions |
| Combined board map checks | 100.0% | Baseline | 412,278 probe cells and 32 multiport maps |
| Film Power material grids | 100.0% | Baseline | All three grid sizes matched |
| Film Power native file checks | 100.0% | Baseline | 56 component moves verified |
| Open losses checked on four grids | 100.0% | Baseline | 56 on each grid, direct checks passed |
| LoopViz operating current coverage | 52.6% | Baseline | 140 of 266 paths at 132 V Drive |
| Revised full ground planes | 100.0% | +50.0 points | Main and Power complete at 0.075 mm |
| Target cooling reservoir loads | 100.0% | Baseline | 24 of 24 loads, 3,888 equal-lead cases |
| 132 V Clean capacitor cases | 100.0% | Baseline | 162 on the 0.5 mm target grid |
| C30 heat source comparisons | 100.0% | Baseline | 2 cooling conditions on 2 grids |
| Panel viewer checks | 100.0% | Baseline | Desktop and phone layouts |
| Changed branch contact pairs | 100.0% | Baseline | 66 Power and 10 Main contact pairs below limit |
| Power branch checks | 100.0% | +11.1 points | 18 below limit in 18 of 18 checks |
| Power path calculations | 100.0% | +23.8 points | 21 of 21 changed paths excluding ground |
| Panel clearance trials | 100.0% | Baseline | 2,124 projections, 1,116 fit the 112 mm trial at 11.5 mm depth |
| Main connector pair spacing | 100.0% | Baseline | 300 of 300 projected pairs clear |
| Main latch clearance | 100.0% | Baseline | 8 of 8 projected latches clear |
| Power heat grids | 100.0% | Baseline | 2, 1 and 0.5 mm rebuilt and verified |
| KiCad project checks | 100.0% | Baseline | 3 of 3 boards passed ERC and DRC |
| Power feed resistance limits | 100.0% | +33.3 points | 3 of 3 branches on both grids |
| Power feed contact paths | 100.0% | Baseline | 7 of 7 contact paths on both grids |
| Reverb ground pickup | 100.0% | Baseline | 21 of 21 probes repeated |
| Return filter comparisons | 100.0% | Baseline | 12 of 12 board, selection and drive comparisons read back |
| BRK_OUT reroute grid test | 100.0% | Baseline | Both grids below 25 mΩ, native replay pending |
| Combined numbered pad comparison | 100.0% | Baseline | 1,129 of 1,129 matched, 49 intentional open contacts |
| Combined board KiCad checks | 100.0% | Baseline | 3 of 3 projects and 55 sheets |
| 376 kHz time coverage | 100.0% | +0.0 points | 720 of 720 cycles reached |
| 424 kHz time coverage | 100.0% | +1.4 points | 720 of 720 cycles reached |
| 132 V opening comparisons | 100.0% | Baseline | 4 of 4 model comparisons within the limit |
| Vertical plug trial | 100.0% | Baseline | 8 of 8 adverse projections clear adjacent courtyards |
| Power mating projections | 100.0% | Baseline | 26 of 26 modeled interfaces |
| Power vent and relief slots | 100.0% | Baseline | 20 of 20 preserved |
| Main changed copper paths | 97.1% | Baseline | 33 of 34 networks, full ground plane pending |
| Main access heat grids | 100.0% | Baseline | 3 of 3 grids read back at 2, 1 and 0.5 mm |
| Main numbered pad comparison | 100.0% | Baseline | 338 of 338 pads matched |
| Power resistor placement | 100.0% | Baseline | 2 of 2 bodies clear at 56 mm pitch |
| Main access trial KiCad checks | 100.0% | Baseline | 4 of 4 DRC, opens, parity and ERC checks |
| Main vertical panel header checks | 100.0% | Baseline | 8 of 8 rerouted connectors passed KiCad checks |
| One millimeter operating comparisons | 100.0% | Baseline | 24 electrical loads at two cooling levels |
| C30 hot pad source checks | 50.0% | Baseline | 2 of 4 matched grid and cooling cases |
| Power drawing layer controls | 100.0% | Baseline | 6 views each at desktop and phone width |
| Board reader screen sizes | 100.0% | Baseline | Four equations and 35 links at each width |
| C601 grid comparisons | 100.0% | Baseline | 2 paths on 8 grids, repeated on both drawings |
| Reverb revised heat grids | 100.0% | Baseline | 2.0, 1.0 and 0.5 mm grids rebuilt |
| Reverb pad comparison | 100.0% | Baseline | 250 pads incl. 8 intentional opens |
| Reverb corrected copper probes | 100.0% | Baseline | 3 of 3 paths solved twice at 10 mA |
| Reverb plug board files | 100.0% | Baseline | 20 of 20 files matched after independent rebuild |
| Reverb plug route comparisons | 100.0% | Baseline | 54 unchanged nets and 3 rerouted nets |
| T05-F saved drive records | 100.0% | +22.2 points | 9 of 9 saved and verified |
| T05-F long averaged runs | 100.0% | +50.0 points | 4 of 4 cases reached 720 cycles |
| Native board inventory | 100.0% | Baseline | 449 footprints across 8, 6 and 4 layers |
| Ground reference models | 100.0% | +50.0 points | 2 of 2 Power layouts solved at 75 µm |
| Reverb heat placement tests | 100.0% | Baseline | Face, origin, plug height and area tests passed |
| C12 power split | 100.0% | Baseline | 24 electrical loads checked for current and power balance |
| Reverb coordinate checks | 100.0% | Baseline | 3 rigid placements and 1 rejected reflection |
| Integrated file verification | 100.0% | Baseline | 110 files matched after the second KiCad pass |
| Changed Power net responses | 100.0% | Baseline | B_PRE, B_EARLY, HREF and the two new links |
| Revised Power thermal grids | 100.0% | Baseline | 2, 1 and 0.5 mm grids verified |
| Assembled schematic checks | 100.0% | Baseline | 55 of 55 sheets clear enabled checks |
| Assembled PCB checks | 100.0% | Baseline | 3 of 3 boards clear DRC and drawing parity |
| Warm winding comparisons | 100.0% | Baseline | 3 simulations and 9 events |
| Power pad readback | 100.0% | Baseline | 574 pad and hole positions matched |
| Ground model setup | 100.0% | Baseline | 9,378,646 connected nodes in the new Power model |
| Review board set | 100.0% | Baseline | 3 KiCad projects assembled, 110 native files |
| H4 revision tolerance check | 100.0% | Baseline | 218 local pairs clear 0.150 mm loss |
| Centered copper tolerance check | 100.0% | Baseline | 218 fixed pairs passed the 0.150 mm case |
| T05-F continuous drive sources | 100.0% | +50.0 points | 2 of 2 full analog traces saved |
| Shared footprint library checks | 100.0% | Baseline | 3 board libraries agree on shared footprint files |
| Spacing rule comparisons | 100.0% | Baseline | 399,104 of 399,104 net and layer cases matched |
| Slot project file checks | 100.0% | Baseline | 69 of 69 native files matched |
| Slot layout fault tests | 100.0% | Baseline | 23 of 23 deliberate faults detected |
| C12 supply path probes | 100.0% | Baseline | 9 B_PRE and 5 B_EARLY paths solved |
| Hardware ground clearances | 100.0% | Baseline | H1 and H4 on In1 and In6 after refill |
| Slot clearance after refill | 100.0% | Baseline | 2 of 2 slots leave 1.400 mm to ground copper |
| Slot revision native checks | 100.0% | Baseline | Board, open nets, drawing match and schematic |
| T05-F loss assignments checked | 100.0% | Baseline | 384 driven and 192 idle cases tallied |
| Revised filter surface paths | 100.0% | Baseline | 24 of 24 nominal paths clear 8 mm |
| T05-E 376 kHz long run | 16.1% | Baseline | 116 cycles reached before solver stopped |
| Revised Power project | 100.0% | Baseline | 69 of 69 native files verified |
| Short surface paths with slots | 100.0% | Baseline | 24 of 24 at least 8 mm |
| T05-F short pulse cases | 100.0% | +50.0 points | 4 of 4 component and frequency cases |
| Slotted Power board connection tests | 100.0% | Baseline | 23 of 23 inserted faults detected |
| Slotted Power board air gap fixes | 100.0% | Baseline | 2 of 2 bend violations cleared |
| Power numbered PCB pads | 100.0% | Baseline | 546 of 546 match exported nets |
| Existing boards with corrected rules | 100.0% | +66.7 points | 3 of 3 board checks recorded |
| Board rule sets compared | 100.0% | Baseline | Main, Power and Control, Reverb |
| Power mounting bores screened | 100.0% | Baseline | 6 reviewed, H1 and H4 need changes |
| T05-F 376 kHz step sizes | 100.0% | Baseline | 10 ns and 5 ns verified |
| Power schematic pin comparison | 100.0% | Baseline | 545 original pins plus 6 new pins |
| T05-F independent bias comparisons | 100.0% | Baseline | 8 of 8 paired checks |
| Power R550–R552 spacing fixes | 100.0% | Baseline | 4 of 4 clearance errors cleared |
| T05-F heat map views | 100.0% | Baseline | 560 views at 2 screen widths |
| C12 discharge combinations | 100.0% | Baseline | 864 of 864 cases calculated |
| T05-F heat solver groups | 100.0% | +0.0 points | 16 of 16 groups checked |
| T05-F plane replays | 100.0% | +16.7 points | 6 of 6 grids repeated |
| T05-E and F shared pad temperatures | 100.0% | Baseline | 58 pad groups × 1,328 cases |
| T05-D saved drive records | 100.0% | +11.1 points | 9 of 9 saved cases |
| T05-E saved drive records | 100.0% | +25.0 points | 8 of 8 load and pulse cases |
| T05-F copper viewer | 100.0% | Baseline | 34 named nets at 2 screen widths |
| T05-E short pulse cases | 100.0% | +50.0 points | 4 of 4 pulse records simulated |
| T05-E averaged endurance | 100.0% | +50.0 points | 4 of 4 runs reached 720 cycles |
| T05-F input heat cases | 100.0% | +6.3 points | 80 of 80 steady heat cases |
| T05-F electrical loads | 100.0% | Baseline | 576 of 576 load records checked |
| T05-F closed-contact model | 100.0% | Baseline | 72 of 72 support-load balances |
| T05-F thermal grids | 100.0% | Baseline | 4 grid sizes at 2 copper thicknesses |
| T05-F input resistance comparison | 100.0% | Baseline | 5 grids at 2 copper thicknesses |
| T05-F signal networks | 100.0% | Baseline | 30 nets at 2 copper thicknesses |
| T05-F filter copper windows | 100.0% | Baseline | 25 of 25 local comparisons matched |
| T05-F electrical fault tests | 100.0% | +0.0 points | 28 of 28 faults rejected, 1 valid rename accepted |
| T05-F native project files | 100.0% | Baseline | 15 of 15 saved files verified |
| T05-F land plots | 100.0% | Baseline | 16 pads on each of 3 layers |
| T05-F PCB connections | 100.0% | Baseline | 118 of 118 required links routed |
| T05-E drive isolation | 100.0% | Baseline | 2 of 2 recorded signals compared |
| Revised board heat sources | 100.0% | Baseline | 53 parts and 3 feed resistors matched |
| Repeated winding circuit runs | 66.7% | +33.3 points | 2 of 3 runs verified |
| Revised board loss inputs | 100.0% | Baseline | 38 of 38 comparisons rebuilt |
| T05-D 20 kHz drive cases | 77.8% | +22.2 points | 7 of 9 solved with checked limits |
| Revised board heat locations | 100.0% | Baseline | 33 Power and 20 Reverb positions found |
| T05-D and T05-E sheet links | 100.0% | Baseline | 10 of 10 sheets at both widths |
| T05-D and T05-E project guide | 100.0% | Baseline | 2 of 2 screen widths checked |
| T05-E independent bias comparisons | 100.0% | +50.0 points | 8 of 8 voltage and gain pairs |
| T05-E full circuit calibration | 100.0% | Baseline | 2 of 2 resistor limits solved |
| T05-E rail repeat checks | 100.0% | +33.3 points | 6 of 6 maps replayed |
| T05-E layer and transfer views | 100.0% | Baseline | 560 views at each of 2 widths |
| T05-E shared pad readings | 100.0% | Baseline | 75,696 of 75,696 matched |
| T05-E heat map data | 100.0% | Baseline | 80 of 80 cases exported twice |
| T05-E heat comparisons | 100.0% | +1.8 points | 1,328 of 1,328 calculated |
| T05-E heat case groups | 100.0% | +12.5 points | 16 of 16 groups calculated |
| T05-E heat record checks | 100.0% | Baseline | 16 of 16 groups verified |
| T05-E R17 heat response | 100.0% | Baseline | 16 of 16 two-load comparisons |
| R5 and R17 drawing comparisons | 100.0% | Baseline | 3 of 3 views matched the boards |
| T05-E electrical heat inputs | 100.0% | Baseline | 576 of 576 loads verified |
| T05-E supply and ground solves | 100.0% | +33.3 points | 6 of 6 current maps |
| T05-D lower pulse results | 100.0% | Baseline | 3 of 3 runs calculated |
| T05-E local copper comparisons | 100.0% | Baseline | 25 of 25 field grids matched |
| T05-C supply-loss checks | 100.0% | Baseline | 9 of 9 model checks run |
| T05-E copper heat grids | 100.0% | Baseline | 8 of 8 grids verified |
| T05-C stack-specific pulses | 100.0% | Baseline | 4 of 4 cases replayed |
| T05-D low-side time steps | 100.0% | Baseline | 2 of 2 step sizes checked |
| T05-D layer and transfer views | 100.0% | Baseline | 560 views at each width |
| T05-E signal and output paths | 100.0% | Baseline | 27 signal nets and both output junctions |
| T05-C separate stack trials | 100.0% | +25.0 points | 4 of 4 switched comparisons |
| T05-D rail repeat checks | 100.0% | Baseline | 6 of 6 repeated |
| T05-D heat map data | 100.0% | Baseline | 80 of 80 map sets generated |
| T05-D and T05-C terminal comparisons | 100.0% | Baseline | 57 sites across 1,328 matched cases |
| T05-D whole-board heat sweep | 100.0% | +0.0 points | 1152 of 1,152 solved |
| T05-D finer heat comparisons | 100.0% | +13.6 points | 176 of 176 solved |
| T05-E native files | 100.0% | Baseline | 14 of 14 checked after saving |
| T05-E copper, mask and paste | 100.0% | Baseline | 12 pads on each of 3 plots |
| T05-E board connections | 100.0% | Baseline | 115 of 115 connected, 0 DRC issues |
| T05-E drawing inspection | 100.0% | Baseline | 2 new sheets read, 3 identical to T05-D |
| T05-E schematic connections | 100.0% | Baseline | 147 of 147 match both exports |
| T05-E netlist tests | 100.0% | Baseline | 14 expected results, including a short across R17 |
| T05-D compact filter sweep | 100.0% | Baseline | 6,553,600 tolerance calculations |
| T05-D electrical heat inputs | 100.0% | Baseline | 576 replayed with the original loads |
| T05-D supply and ground solves | 100.0% | +16.7 points | 6 of 6 plane models |
| T05-D independent filter checks | 100.0% | Baseline | 11,520 of 11,520 matched |
| T05-D resistor and capacitor search | 100.0% | Baseline | 551 settings at each of 5 grades |
| T05-D installed ±0.05% settings | 100.0% | Baseline | 31 of 551 estimated within limits |
| T05-D filter capacitance paths | 100.0% | Baseline | 21 paths from 3 filter nets |
| T05-D signal and output paths | 100.0% | Baseline | 26 signal paths and 2 output junctions |
| T05-D filter field models | 100.0% | +12.0 points | 25 of 25 calculated |
| T05-D thermal grids | 100.0% | Baseline | 8 of 8 material grids |
| T05-C long averaged voltage checks | 100.0% | Baseline | 1,406 readings, 0 misses |
| Revised can controls | 100.0% | Baseline | 768 settings at each of 2 widths |
| Revised can calculator | 100.0% | Baseline | 77,760 matched, 466 reached 105 °C |
| Revised paired can temperatures | 100.0% | Baseline | 15,552 checked, 995 reached 105 °C |
| Independent C29 and C30 cooling paths | 100.0% | Baseline | 77,760 comparisons completed |
| Fixed setting, 720 cycles | 100.0% | +100.0 points | Both averaged limits checked |
| Can heat response, both grids | 100.0% | +1.0 points | 96 of 96 matched loads and grids |
| T05-D native files | 100.0% | Baseline | 14 of 14 checked after saving |
| T05-D drawing inspection | 100.0% | Baseline | 5 sheets read, both trim positions open |
| T05-D board connections | 100.0% | +100.0 points | 114 of 114 connected, 0 DRC issues |
| T05-D copper, mask and paste | 100.0% | Baseline | 10 pads on each of 3 plots |
| Drawn stack, switched bridge | 100.0% | Baseline | 2 of 2 passed |
| T05-D schematic electrical checks | 100.0% | Baseline | 5 sheets, 0 ERC violations |
| T05-D prior files | 100.0% | Baseline | 14 of 14 T05-C files unchanged |
| T05-D resistor choices | 100.0% | Baseline | R5 and R6 matched to China listings |
| Revised three-tone reader | 100.0% | Baseline | 10,368 settings at each of 2 widths |
| T05-C switched cycle limits | 100.0% | +0.0 points | 10 of 10 read, 5 below limit |
| Revised averaged voltage checks | 100.0% | Baseline | 162 of 162 passed |
| Right channel off, +30 mA with FAULTZ low | 100.0% | Baseline | 972 of 972 within allowance |
| Right channel on, +35 mA with FAULTZ low | 100.0% | Baseline | 972 checked, 959 within allowance |
| Revised filter tone runs | 100.0% | +0.6 points | 162 of 162 runs |
| Revised filter, all three tones | 100.0% | +1.9 points | 54 of 54 assemblies |
| Fixed setting, switched bridge | 100.0% | +50.0 points | 2 of 2 complete, 1 passed |
| R5 and R6 grade estimates | 100.0% | +0.0 points | 9 of 9, 5 positive estimates |
| Revised heat map controls | 100.0% | Baseline | 144 pairs per width and 432 part selectors |
| Revised circuit heat viewer | 100.0% | Baseline | 50 sections, 24 loads, 2 cooling paths, 2 widths |
| Heat balance on the revised layout | 100.0% | Baseline | 107 within the 1 µW numerical limit |
| Discharge layout heat comparisons | 100.0% | +0.9 points | 107 of 107 matched cases |
| Switching waveform reader | 100.0% | Baseline | 4 earlier traces matched at 5 and 10 ns |
| Main, Power and Reverb board peaks | 100.0% | Baseline | 3 boards across 48 fine-grid cases |
| C29 and C30 pad reductions | 100.0% | Baseline | Both pads cooler in all 48 comparisons |
| Discharge layout fine heat maps | 100.0% | +2.1 points | 48 of 48 cooling and load cases |
| Joint switching and average screen | 100.0% | Baseline | 551 trial corrections per material group |
| T05-C board capacitance pilots | 100.0% | +16.7 points | 4 corrected passes, 2 uncorrected failures |
| Earlier switching offsets | 100.0% | Baseline | 6 compared against the averaged bridge |
| Capacitor calculator uncertainty cases | 100.0% | Baseline | 3,150 per screen width |
| Capacitor calculator selection cases | 100.0% | Baseline | 675 per screen width |
| T05-C copper page | 100.0% | Baseline | 23 equations and 32 links at both widths |
| Matched lower-limit corrections | 100.0% | Baseline | Both corrected models passed at cycle 18 |
| T05-C capacitor reader inputs | 100.0% | Baseline | 9 winding settings and 15 C9 listings |
| 220 V Drive pad comparisons | 100.0% | Baseline | C29 and C30, two cooling models |
| Fixed setting, short run | 100.0% | Baseline | 2 complete, 0 failed |
| 10 ns end-window captures | 100.0% | Baseline | Both ended without usable samples |
| Fixed capacitor adjustment search | 100.0% | Baseline | 351 estimates across 5 board models |
| Fixed capacitor model comparisons | 100.0% | Baseline | 9 settings, 2 limits and 5 board models |
| Combined board material trials | 100.0% | +16.7 points | 6 of 6 field solutions |
| C4 through C9 catalog checks | 100.0% | Baseline | 20 of 28 listings showed stock |
| C9 values with in-stock alternatives | 100.0% | Baseline | 7.5, 27 and 43 pF at 50 V |
| Revised filter additional tones | 88.9% | +2.8 points | 96 of 108 runs |
| Filter compensation estimates | 100.0% | +0.0 points | 9 winding and port shunt settings |
| C9 first mainland listings | 100.0% | Baseline | 11 showed stock and 3 showed none |
| Filter field model variants | 100.0% | +5.3 points | 19 of 19 settings solved |
| Copper field solver tests | 100.0% | Baseline | 5 checks passed |
| Filter copper areas | 100.0% | Baseline | 3 complete signal paths over the ground plane |
| Control power-loss scenarios | 100.0% | Baseline | 136 ordinary and 80 starting from a prior state |
| Fine grid, target cooling | 100.0% | Baseline | 24 of 24 loads, both can pads cooler |
| First-tone voltage margins | 100.0% | Baseline | 54 of 54 improved and within limits |
| Right channel off, +25 mA with FAULTZ low | 100.0% | Baseline | 323 fit, 1 over the allowance |
| T05-B and C bootstrap connections | 100.0% | Baseline | 4 pairs on each native board |
| Right channel off, first tones | 100.0% | Baseline | 324 fit at +30 mA, 0 over |
| Passive clamp, 1 mA credited | 100.0% | Baseline | 646 fit at +35 mA, 2 over |
| Passive clamp, no credit | 100.0% | Baseline | 644 fit at +35 mA, 4 over |
| Selection tones at +30 mA | 100.0% | Baseline | 640 fit, 8 over the allowance |
| Selection tones at +35 mA | 100.0% | Baseline | 648 fit, 0 over the allowance |
| Earlier heat viewer after update | 100.0% | Baseline | 144 map pairs at each of 2 widths |
| 220 V Clean sampling comparison | 100.0% | Baseline | 64, 128 and 256 steps per cycle |
| Heat map data pilot | 100.0% | Baseline | 12 of 12 face maps reconstructed |
| Paired can temperatures at 1 mm | 100.0% | Baseline | 7,285 below 105 °C, 491 at or above |
| Separate can cooling paths at 1 mm | 100.0% | Baseline | 38,880 of 38,880 compared |
| Revised Power reader | 100.0% | Baseline | 2 of 2 screen widths checked |
| Nominal winding detector replay | 100.0% | Baseline | 28 compared, 26 clear, 2 above limit |
| Discharge layout at 1 mm | 100.0% | Baseline | 52 of 52 cases |
| Can heat response, target at 1 mm | 100.0% | Baseline | 24 of 24 loads |
| Held switching endpoints | 0.0% | Baseline | 0 of 2 verified, 1 retry needed |
| Independent C30 KiCad project | 100.0% | Baseline | 67 of 67 native files verified |
| Power, target cooling at 1 mm | 100.0% | Baseline | 24 of 24 loads |
| Power ground comparison | 100.0% | Baseline | 1 of 1 full planes solved |
| Revised filter selection tones | 100.0% | +7.4 points | 54 of 54 assemblies |
| Widened Power branch checks | 100.0% | Baseline | 30 of 30 resistance checks |
| Widened Power thermal grids | 100.0% | Baseline | 3 of 3 grids rebuilt |
| Widened B_RAW feed paths | 100.0% | Baseline | 8 of 8 endpoints below 200 mΩ |
| Widened discharge route, trace faults | 100.0% | Baseline | 47 of 47 breaks retained a path |
| Fixed-trim phone settings | 100.0% | Baseline | 1,944 of 1,944 settings verified |
| Power diode ground comparison | 100.0% | Baseline | 1 of 1 full-plane solves at 0.075 mm |
| T05-C layer and transfer views | 100.0% | Baseline | 560 map views at each screen size |
| T05-C power plane repeat checks | 100.0% | Baseline | 6 of 6 results reproduced |
| B and C matched rail cases | 100.0% | Baseline | 10 on each board |
| T05-C heat map data | 100.0% | Baseline | 80 of 80 data sets generated |
| T05-C finer heat comparisons | 100.0% | +4.5 points | 176 of 176 cases |
| 15.75 V increased-input heat cases | 100.0% | Baseline | 122 of 122 cases verified |
| Fixed-trim reader combinations | 100.0% | Baseline | 1,944 settings at each of two screen sizes |
| Separate discharge route, trace faults | 100.0% | Baseline | 44 of 44 modeled trace breaks retained a path |
| T05-B rail sensitivity comparisons | 100.0% | Baseline | 141 of 141 cases verified |
| T05-C electrical heat inputs | 100.0% | Baseline | 576 of 576 input loads |
| T05-C whole-board heat sweep | 100.0% | Baseline | 1,152 cases on the 1 mm grid |
| T05-B 15.75 V first heat comparison | 100.0% | Baseline | 24 initial cases and 12 finer checks |
| T05-C supply and ground solves | 100.0% | +16.7 points | 6 of 6 plane models |
| Power diode branch resistance | 100.0% | Baseline | 30 of 30 comparisons under 200 mΩ |
| 15.75 V model baseline replay | 100.0% | Baseline | 288 of 288 loads matched at 15 V |
| Power diode route replay | 100.0% | Baseline | 1 of 1 boards reproduced exactly |
| T05-C pad detail views | 100.0% | Baseline | 4 of 4 views verified |
| T05-C thermal grids | 100.0% | Baseline | 4 grid sizes for each copper thickness |
| T05-C signal and output paths | 100.0% | Baseline | 26 signal nets and 2 output junctions |
| T05-C native files | 100.0% | Baseline | 14 of 14 files verified |
| T05-C copper, mask and paste | 100.0% | Baseline | 8 pads on 3 plots |
| T05-C drawing inspection | 100.0% | Baseline | 5 of 5 sheets reviewed |
| T05-C board connections | 100.0% | Baseline | 114 joined with zero parity issues |
| T05-C schematic connections | 100.0% | Baseline | 145 pins match T05-B |
| T05-C schematic electrical checks | 100.0% | Baseline | 5 sheets with no violations |
| Fixed assembly frequency checks | 100.0% | +1.9 points | 108 of 108 added runs verified |
| Original fixed-trim level checks | 100.0% | Baseline | 54 assemblies at 3 tones |
| Original fixed-trim current review | 100.0% | Baseline | 1,944 cases fit with 35 mA extra |
| T05-B PTFR footprint review | 100.0% | Baseline | 4 of 4 need larger pads for the maker’s pattern |
| T05-B finer heat comparisons | 100.0% | +2.3 points | 176 of 176 verified |
| T05-B layer and transfer views | 100.0% | Baseline | 560 checks at each of 2 widths |
| T05-B power plane repeat checks | 100.0% | Baseline | 6 of 6 solutions reproduced |
| T05-B heat map data | 100.0% | Baseline | 57 part readings per case |
| T05-B whole-board heat sweep | 100.0% | Baseline | 576 loads at 2 cooling conditions |
| T05-B electrical heat inputs | 100.0% | Baseline | 4 resistor sets with 144 loads each |
| C29 and C30 space checks | 100.0% | Baseline | 212 Power and 140 Main footprints |
| Control resistor power checks | 100.0% | Baseline | 4 sets at 2 supply conditions |
| T05-B copper heat pilot | 100.0% | Baseline | 2 current sums matched tile losses |
| T05-B power plane calculations | 100.0% | +16.7 points | 2 coarse and 4 fine |
| T05-B current paths | 100.0% | +6.7 points | 30 of 30 named nets |
| T05-B thermal grids | 100.0% | Baseline | 2 copper choices at 4 sizes |
| T05-A heat viewer parts | 100.0% | Baseline | 55 of 55 electrical parts |
| T05-A layer and transfer views | 100.0% | Baseline | 364 checks at each of 2 widths |
| Revised 36 ms averaged cases | 100.0% | Baseline | 2 of 2 stayed in range |
| Control change simulations | 100.0% | Baseline | 64 histories cross-checked |
| T05-A heat map data | 100.0% | Baseline | 4 layers and 3 heat paths per case |
| T05-B board viewer | 100.0% | Baseline | 61 of 61 parts selectable |
| T05-B viewer paths | 100.0% | Baseline | 30 named nets and 1 open pin |
| C29 and C30 screen controls | 100.0% | Baseline | 768 checks at each of 2 widths |
| T05-B output copper comparison | 100.0% | Baseline | 6 of 6 match T05-A |
| C29 and C30 heat paths | 100.0% | +1.0 points | 48 coarse and 48 fine |
| C29 and C30 independent lead checks | 100.0% | Baseline | 542 pairs reached 105 °C or higher |
| Short switching comparison | 100.0% | Baseline | 6 of 12 earlier cases and 6 of 6 revised cases passed |
| T05-A heat balance | 100.0% | Baseline | 612 of 612 cases |
| Repeated winding overload review | 100.0% | Baseline | 11 clear the opening limit, 17 fail |
| T05-B native files | 100.0% | Baseline | 13 of 13 checked |
| T05-B schematic review | 100.0% | Baseline | 5 of 5 sheets inspected |
| T05 peak heat checks at 0.125 mm | 100.0% | +75.0 points | 4 of 4 key cases |
| T05-B board connections | 100.0% | Baseline | All 114 connected, 0 parity issues |
| T05 finer heat comparisons | 100.0% | +12.5 points | 52 at each of two spacings |
| T05-B pin comparison | 100.0% | Baseline | 145 of 145 pin assignments |
| T05-B schematic electrical checks | 100.0% | Baseline | 5 sheets with zero ERC findings |
| T05 board heat inputs | 100.0% | +28.6 points | 252 of 252 electrical load cases |
| T05 whole-board cooling sweep | 100.0% | Baseline | 2 cooling conditions per case |
| Revised 784 pF switching cases | 100.0% | +16.7 points | 6 of 6 passed in cycles 14–18 |
| T05 extra fine grids | 100.0% | Baseline | 2 grids at 0.125 mm |
| T05 whole-board heat pilot | 100.0% | Baseline | 3 grids for one driven load |
| T05-B placement trial | 100.0% | Baseline | 2 new resistors placed |
| Revised switching time step comparisons | 100.0% | +50.0 points | 2 of 2 at 5 ns |
| T05 copper loss pilot | 100.0% | Baseline | 2 loads, 2 copper widths and 3 feed paths |
| Winding sensor gain limits | 100.0% | +14.3 points | 7 of 7 waveforms |
| Winding repeat comparisons | 100.0% | +14.3 points | 11 passed and 17 failed |
| Longer winding restart comparisons | 100.0% | +25.0 points | 4 of 4 waveform runs |
| T05 thermal grids | 100.0% | Baseline | 3 spacings at both copper widths |
| T05 viewer port controls | 100.0% | Baseline | 30 nets at two screen widths |
| Switching time step comparisons | 100.0% | +25.0 points | 4 of 4 repeated at 5 ns |
| T05 board viewer layers | 100.0% | Baseline | 4 of 4 copper layers extracted |
| T05 current paths | 100.0% | +3.3 points | 30 nets at both copper widths |
| Extended matched-pair runs | 100.0% | +50.0 points | Both averaged limits through cycle 720 |
| Driven switching cases | 100.0% | +8.3 points | 6 passed and 6 failed |
| Driven capacitor current measurements in simulation | 100.0% | +33.3 points | 2 capacitors in 12 runs |
| Switching waveform balance checks | 100.0% | +33.3 points | 5 cycles in 12 runs |
| Revised 784 pF voltage limits | 100.0% | +50.0 points | Both averaged limits in range at cycle 18 |
| T05 project files | 100.0% | +0.0 points | Revised copper saved. All 13 files verified. |
| T05 three-terminal comparisons | 100.0% | Baseline | 2 legs × 3 copper conditions × 2 grids |
| T05 local heat comparison | 100.0% | Baseline | 35 and 70 µm rerun with the filled-plane geometry |
| T05 70 µm output copper checks | 100.0% | Baseline | 12 of 12. Worst fine-grid result 6.65 mΩ. |
| Revised T05 output spacing corrections | 100.0% | +25.0 points | All 4 cleared. No board violations. |
| Revised T05 output copper checks | 100.0% | Baseline | 2 legs × 2 copper conditions × 3 grid sizes |
| Filter resistance estimates | 100.0% | Baseline | Two with voltage margin and two below the limit |
| Original T05 output copper checks | 100.0% | Baseline | 2 legs × 2 copper conditions × 3 grid sizes |
| Selected-pair supply comparisons | 100.0% | Baseline | 38 within the old allowance and 216 with 35 mA added |
| Distinct 6.5 µH pair tests | 100.0% | Baseline | 41 passed and 7 missed the short voltage limits |
| T05 drawing inspection | 100.0% | Baseline | 5 sheets and 8 detail views |
| Capacitor pairing trials | 100.0% | +3.6 points | 28 of 28 passed the short voltage check |
| T05 thermal via connections | 100.0% | Baseline | 32 of 32 directly tied to both ground layers |
| Added T05 electrical rules | 100.0% | Baseline | 4 default checks enabled. Zero open findings. |
| T05 schematic electrical checks | 100.0% | +0.0 points | All 5 sheets pass with no ignored checks |
| T05 front reference labels | 100.0% | Baseline | 59 of 59 clear the solder openings and other labels |
| T05 board connections | 100.0% | +68.2 points | 110 of 110 joined. No rule or net mismatches. |
| Carrier drawing pin comparison | 100.0% | +0.0 points | 141 of 141 match after the footprint rename |
| Extended winding waveforms | 100.0% | +33.3 points | All 3 earlier 10 µH cases still outside limits |
| Carrier package checks | 100.0% | Baseline | 15 footprint types matched their pin sets |
| Carrier thermal hole comparisons | 100.0% | Baseline | 18 conditions × 5 patterns |
| 6.5 µH extended tone checks | 100.0% | +33.3 points | 1 lower run inside, 2 upper runs high |
| Passive tray comparisons | 100.0% | Baseline | 464 modeled load cases checked |
| Driven bridge command replays | 100.0% | +25.0 points | 4 matched the original voltage |
| Local footprint exports | 100.0% | Baseline | KiCad rendered both test footprints |
| Carrier pin list | 100.0% | Baseline | 140 assigned, 1 intentional open |
| 680 nF China listings | 100.0% | Baseline | 4 showed stock, 0 fully qualified |
| Capacitor current estimates | 100.0% | Baseline | 54 audio cases × 3 carrier frequencies |
| 75 mm heat sink comparison | 100.0% | +0.0 points | 416 below 97 °C, 48 above |
| Paired capacitor loss cases | 54.2% | +2.1 points | 8,424 calculated, 7,128 pending |
| Capacitor calculator checks | 50.0% | Baseline | 38,880 results matched at 1 mm |
| First filter spread current comparisons | 100.0% | Baseline | 236 within +35 mA, 4 over |
| Unequal capacitor cooling comparisons | 50.0% | Baseline | 23,328 compared on the 1 mm grid |
| Heat and speaker power matches | 100.0% | +0.0 points | 24 loads matched to 19 speaker waveforms |
| Added 35 mA by tap, 220 V | 100.0% | Baseline | 240 below 97 °C with restricted cooling |
| Added 35 mA by tap, 120 V | 100.0% | Baseline | 176 below 97 °C, 48 over at 132 V |
| 24-load heat map controls | 100.0% | Baseline | 144 board views on each of 2 screen sizes |
| Circuit heat comparisons | 100.0% | +0.0 points | 2,400 results verified on both screen sizes |
| Idle and line voltage heat cases | 100.0% | +2.5 points | 40 solved and checked |
| 0 Ω link locations | 100.0% | Baseline | 0 fit the tested crossings |
| Wire jumper pairs | 100.0% | Baseline | 0 cleared both pads |
| 20 Hz current checks at fixed gain | 100.0% | Baseline | 162 within the original allowance, 54 over |
| Filter spread circuit checks | 100.0% | +15.4 points | 8 passed, 5 failed |
| Added 35 mA supply tests | 100.0% | +2.6 points | 464 passed the input checks |
| Added 35 mA with restricted cooling | 100.0% | Baseline | 416 below 97 °C, 48 failed |
| Matched pair circuit checks | 100.0% | +12.5 points | 6 passed, 2 failed |
| 1 kHz current checks at fixed gain | 100.0% | Baseline | 216 within the original allowance |
| Measured-resistance model reruns | 100.0% | +1.4 points | 120 passed, 24 failed |
| Distinct earlier filter conditions | 100.0% | Baseline | 96 passed, 10 low, 2 high |
| Extended part heat inputs | 100.0% | Baseline | 24 cases × 432 locations, 53 unknown losses per case |
| 14-load heat map controls | 100.0% | Baseline | 84 map views at each of two widths |
| Additional three-board heat cases | 100.0% | +5.6 points | 36 solved and checked |
| Layer pair removal trials | 100.0% | Baseline | 22 combinations screened at fixed placement |
| Filter calculator voltage checks | 100.0% | Baseline | 216 input sets × 18 endpoints matched |
| Filter spread AC comparisons | 100.0% | +11.1 points | 180 matched, 0 failed |
| Part and current map pilot | 100.0% | Baseline | 36 views at each of two screen widths |
| Revised board part heat inputs | 100.0% | Baseline | 432 locations × 14 loads, 53 unknown losses per load |
| EL34 half-input high-line waveforms | 100.0% | +0.0 points | 2 solved, both heat calculations complete |
| Drive lead heat trials | 100.0% | +20.0 points | 675 calculated, 10 direct comparisons matched |
| 10 µH bridge power comparisons | 100.0% | Baseline | 99 voltage passes, 5 warm misses, 4 low-resistance misses |
| EL34 heater profiles | 100.0% | Baseline | 19 calculated, 0 outside the warm voltage range |
| 6.5 µH branch current comparisons | 100.0% | Baseline | 416 fit the original budget, 641 fit +30 mA, 648 fit +35 mA |
| 6.5 µH fine and audio sweep | 100.0% | +1.9 points | 54 voltage passes, 0 failed |
| Speaker load sharing checks | 100.0% | Baseline | 36 calculated, 0 pending, no bench approval |
| Added Drive heat comparisons | 100.0% | +12.5 points | 8 balanced, 0 pending |
| Wider review set heat comparisons | 100.0% | +5.0 points | 20 balanced, 0 pending |
| Reverb endpoint load checks | 100.0% | Baseline | 8 passed the output-load check |
| Centered Main heat comparisons | 100.0% | +25.0 points | 4 solved, all 4 heat balances checked |
| Reverb control response | 100.0% | Baseline | 56,000 points compared, final step failed on both builds |
| Original 15 V allowance, fine 20 kHz | 100.0% | Baseline | 13 passed, 5 exceeded 59.600 mA |
| Wider Main changed nets | 100.0% | Baseline | 8 calculated, 133 transfer checks passed |
| Bridge leakage feedback comparisons | 100.0% | Baseline | 4 heat models × 464 loads checked |
| Wider Main short corrections | 100.0% | Baseline | 3 reproduced, 0 left on the revised board |
| Combined heat model at 2 mm | 100.0% | Baseline | 1 solved, all 3 boards balanced together |
| Wider Main review project | 100.0% | Baseline | 59 files checked, 0 KiCad violations |
| Centered Main changed nets | 100.0% | +12.5 points | 8 calculated, 133 transfer checks passed |
| Wider Main vent clearances | 100.0% | Baseline | 2 met the 0.50 mm offset trial |
| Wider Main clearance trial | 100.0% | Baseline | 1 routed trial passed KiCad |
| Winding restart checks at 400 ms | 100.0% | Baseline | 3 completed, 3 blocked a restart |
| Bridge diode heat models | 100.0% | +25.0 points | 4 completed and checked |
| Centered Main heat grids | 100.0% | Baseline | 3 built and checked, temperature solve pending |
| Main review project | 100.0% | Baseline | 59 files checked, 0 KiCad violations |
| 10 µH changed-resistance checks | 100.0% | Baseline | 27 passed, 9 failed |
| Centered Main layout | 100.0% | Baseline | 1 of 1 passed KiCad after a silkscreen fix |
| Main vent offset checks | 100.0% | Baseline | 16 complete, 0 aligned with a vent center |
| C29 and C30 heat trials | 100.0% | Baseline | 3,564 completed, 2,837 below 105 °C, 727 at or above |
| 10 µH fixed-resistance comparison | 100.0% | Baseline | 72 passed, 0 failed |
| Power review project | 100.0% | Baseline | 1 of 1 passed KiCad checks |
| Routed boards | 100.0% | +0.0 points | 3 of 3 |
| Revised Power board heat comparisons | 100.0% | Baseline | 8 of 8 completed |
| Added 30 mA supply tests | 100.0% | Baseline | 464 of 464 met voltage limits |
| Added 30 mA with restricted cooling | 89.7% | Baseline | 416 passed, 48 failed |

Read the [heat models](engineering/whole-amp/revision-b-layout/cooling/full.html) and [Power rule checks](engineering/whole-amp/revision-b-layout/evidence/power-review.json). These counts are independent of the owner's loose transformer work.
**Last reported progress · FB-221–223**

| Progress measure | Complete | Change | Verified count |
|---|---:|---:|---|
| Overall build plan | 22.2% | +0.0 points | 4 of 18 milestones signed off |
| T05 loaded readings | 0.0% | Baseline | 0/3 usable. First pilot rejected. No transformer verdict. |
| T05 assembled load contact check | 100.0% | +0.0 points | Expanded from 1/1 to 2/2 consistent readings, before and after soldering. 0 inconsistent. |
| T05 sine comparison | 100.0% | Baseline | 2 of 2 runs complete. 24 traces. 2 shutdown checks passed. 0 failed. No numerical match limit. |
| T05 probe comparison | 100.0% | Baseline | 1 of 1 square-wave comparisons complete. No numerical pass limit. |
| T05 probe compensation | 100.0% | +50.0 points | 2 of 2 passed. 0 failed on the final checks. |
| T05 winding resistance | 0.0% | +0.0 points | 0 of 2 verified readings. Both readings provisional. No winding pass or failure. |
| Rigol CH2 to Siglent CH2 | 100.0% | +0.0 points | 10 of 10 passes. 230 of 230 steps. 690 accepted traces and 190 rejected on timing. Excluded 2 incomplete attempts. Both outputs off. |
| Siglent CH2 comparison | 100.0% | +0.0 points | 230 of 230 steps passed. 690 accepted traces, 190 rejected on timing. Ten full passes. 2 incomplete attempts excluded. Both outputs off. |
| Rigol CH1 return | 100.0% | +0.0 points | 115 of 115 steps passed. 345 accepted traces, 95 rejected on timing. Five full passes. 2 stopped starts excluded. All shutdowns verified. |
| CH2 passes 11–15 | 100.0% | +0.0 points | 115 of 115 new steps passed. 345 accepted traces, 95 excluded by period. Five shutdowns verified. |
| CH2 passes 6–10 | 100.0% | +0.0 points | 115 of 115 new steps passed. 345 accepted traces, 95 excluded by period. Five shutdowns verified. |
| Test B · Rigol CH2 | 100.0% | +0.0 points | 115 of 115 steps passed. 345 accepted traces, 95 rejected by period. Five shutdowns verified. Two early starts excluded. |
| Review corrections | 100.0% | +0.0 points | 18 of 18 task decisions updated. [Current checks](engineering/whole-amp/revision-b/index.html#actions). |
| MSElectronic videos | 100.0% | +0.0 points | 4 of 4 videos. All 45 chapters covered. Four calculation groups passed. |
| Dip investigation | 100.0% | +0.0 points | 23 of 23 settings checked. 69 traces accepted. 19 stale traces excluded. Source unresolved. |
| Four repeat sweeps | 100.0% | +0.0 points | 124 of 124 points checked. 372 readings passed. 3 automatic shutdowns passed, 1 failed and was recovered. |
| Direct audio sweep | 100.0% | +0.0 points | 31 of 31 points recorded, 93 readings, 0 failed points. One screen retry recovered. |
| Rigol CH1 loopback | 100.0% | First report | 3 of 3 functional checks passed, 0 failed. Output on, signal received and automatic shutdown. |
| Whole-amp review · FB-345 | 100.0% | +0.0 points | 18 of 18 tasks assessed. No new sign-offs. All 20 design review areas mapped. |
| Full-band cable screen · FB-345 | 100.0% | +0.0 points | 504 of 504 cases checked. 231 passed and 273 exceeded the proposed 1 dB change. |
| Engineering reader · FB-345 | 100.0% | +0.0 points | 143 of 143 pages checked. 142 passed, 1 failed. The earlier course index points to 43 missing audio files. All 43 transcript hashes match. |
| KiCad inventory · FB-345 | 100.0% | First report | 330 of 330 cataloged files unchanged, 0 mismatches. Includes earlier revisions. |
| Scope Link USB loop | 100.0% | +0.0 points | 9 of 9 reads passed, 0 failed in the first saved loop. |
| Scope Link 1.0 window | 100.0% | +0.0 points | 3 of 3 readings passed, 0 failed. Live resumed. |
| Scope Link run simulation | 100.0% | +0.0 points | 10 of 10 passed, 0 failed. |
| Six-lesson source review | 100.0% | +0.0 points | 6 of 6 reviewed, 0 failed. Checked 79 figures and 24 silent animation samples. |
| Tube amp skill · FB-344 | 100.0% | +0.0 points | 2 of 2 copies passed, 0 failed. All 7 files match. All 16 local links resolve per copy. |
| Saved waveform checks | 100.0% | +0.0 points | 1 tone file and 4 simulations passed, 0 failed. Included in the 8 checks below. |
| Simulation and signal checks | 100.0% | +0.0 points | 8 of 8 passed, 0 failed. Includes a synthetic wet path. |
| Analysis software tests | 100.0% | +0.0 points | 12 of 12 passed, 0 failed. No physical recordings used. |
| Offline planner checks | 100.0% | +0.0 points | 18 of 18 passed, 0 failed. Checked 390 and 1220 px. |
| KiCad file comparison | 100.0% | +0.0 points | 52 of 52 unchanged, 0 mismatches. |
| Engineering reader · FB-344 | 100.0% | +0.0 points | 142 pages checked, 141 passed, 1 failed. The older tube course index points to 43 missing audio files. All 43 transcript hashes match. |
| Tube-amp skill validation | 100.0% | +0.0 points | 2 of 2 copies passed, 0 failed. Project and installed files match. |
| PCB restart links | 100.0% | First report | 2 of 2 offline walks passed, 0 failed. Checked 390 and 1220 px. |
| Engineering reader · FB-343 | 100.0% | First report | 139 of 139 pages checked. 138 passed, 1 failed. The older fundamentals index has 43 unavailable audio links. The 43 transcripts match their saved hashes. |
| Scher’s companion animations | 100.0% | +0.0 points | 42 of 42 sampled, 0 failed. Source review only. |
| Alibaba bench cable cart | 42.9% | +42.9 points | 3 of 7 required lines matched, up from 0. 1 length mismatch. 3 checks open. The conditional cords are separate. |
| Scope Link 0.8 guide navigation | 100.0% | First report | 9 of 9 installed pages opened, 0 failed. Offline software checks only. |
| Mable effects-return sample received | 100.0% | First report | 1 of 1 received. The owner confirmed receipt. Inspection is open. |
| First Mable home gain measurement | 0.0% | +0.0 points | 0 of 1 physical samples measured. No test result yet. |
| Effects-return mute switches timed on hardware | 0.0% | +0.0 points | 0 of 2 switches have a measured closure time. No test result yet. |
| Scope Link CH1 records with scale checks | 100.0% | First report | 120 of 120 passed, 0 failed. 119 of 119 adjacent pairs differed. |
| Scope Link session scenarios | 100.0% | +0.0 points | 14 of 14 passed, up from 8 of 8. 0 failed. |
| Fast CH1 control simulations | 100.0% | +0.0 points | 43 of 43 passed, 0 failed. |
| Scope Link panel command checks on hardware | 48.8% | +27.9 points | 21 of 43 produced the expected effect, up from 9. 22 open. Earlier missing transitions and unconfirmed responses are recorded in the guide. |
| Scope Link fast screen reads | 100.0% | First report | 18 of 18 complete frames passed, 0 failed. All 17 adjacent pairs differed. The installed app averaged 1.54 seconds across ten displayed update intervals. |
| Scope Link USB checks | 100.0% | +33.3 points | 3 of 3 passed, up from 2 of 3. USB detection, single capture and changing live CH1 image. 0 failures in the final check. |
| Scope channels detecting the 1 kHz test signal | 50.0% | +50.0 points | 1 of 2 checked. CH1 passed signal detection, 0 failures, CH2 pending. Baseline 0 of 2. |
| Clock and timer legs traced to the carrier wiring | 100.0% | +100.0 points | 17 of 17 mapped from the chip drawings through the manufacturer’s carrier copper. Baseline was 0 of 17 carrier connections checked. |
| Mable effects-return sample ordered | 100.0% | +0.0 points | 1 of 1 ordered. No further sample needed for the first check. |
| Board positions with a buy or omit decision | 88.0% | +0.0 points | 219 of 249. The order covers 200 and the circuit omits 19. |
| High-voltage filter positions checked for rectifier spacing | 100.0% | +0.0 points | 4 of 4 checked against the Panasonic recommendation, up from 0. None has the recommended 10 mm. |
| Board holds and omissions explained in the buy list | 100.0% | +0.0 points | 49 of 49 have a reason, zero to order and a design record. The prior CSV explained 6 of 49. |
| Board component positions on the buy list | 80.3% | +0.0 points | 200 of 249. Of the other 49, 19 stay empty by design and 30 still need a decision. |
| Revised power supply at 25 W | 100.0% | +0.0 points | 2 of 2 low-mains settings passed in simulation. |
| Mable 25 W model checks at 198 V | 100.0% | +0.0 points | 2 of 2 configurations met the power and distortion limits, up from 1. Reference copper and hot copper with the revised heater divider. |
| Reusable transformer test load | 100.0% | +0.0 points | 3 of 3 positions have a purchase source and a checked sine-wave rating. Initial report was +100.0 points from 0 of 3. |
| Cold starts with the trial preamp heater divider | 100.0% | +0.0 points | 2 of 2 reached the regulated rail and stayed below the 450 mA winding trip, same two results as the last report. |
| 25 W playing-level comparison at 108 V | 100.0% | +50.0 points | 2 of 2 runs complete. The original drive missed the power window. The adjusted drive passed power, distortion and winding limits. |
| Preamp heater divider, single-resistor faults | 100.0% | +100.0 points | 4 of 4 steady-state fault cases stayed below 180 V in the calculation, from a baseline of 0 of 4. |
| Split preamp heater divider, 39 kΩ prototype resistors sourced | 100.0% | +100.0 points | 2 of 2 separately mounted resistor positions have a one-amp purchase line, up from 0 of 2. |
| Clean-channel tone comparison | 100.0% | +0.0 points | 3 of 3 control settings compared at six frequencies. Largest loss at 82.41 Hz was 0.068 dB. |
| Clean-panel fault checks, simulation | 100.0% | +100.0 points | 2 of 2 single faults tested from a baseline of 0 of 2. Both cleared steady panel voltage in the ideal-insulation model and both produced a pulse. |
| Standalone filter reference readings | 100.0% | +0.0 points | 3 of 3 nominal readings independently calculated. All three are available for a shop comparison. |
| Borrowed bridge at full pedal input, simulation | 100.0% | +100.0 points | 1 of 1 new normal-level 1 kHz cases met the mixer voltage range, from a baseline of 0 of 1. |
| One-stage return filter, 2% timing capacitor limits | 100.0% | +100.0 points | 4 of 4 new capacitor pairs stayed within ±0.50 dB through 20 kHz in the nominal winding model. |
| One-stage return filter at strong input | 100.0% | +0.0 points | 2 of 2 strong-input tests reached their mixer targets, at 1 kHz and 20 kHz. |
| Powered effects-return parts with current buy links | 100.0% | +0.0 points | 3 of 3 core part types, up from 0 on the CB-493 buy list. One bridge, one dual filter IC and two output inductors. |
| Relay-control reset voltage limits, calculation | 100.0% | First report | 2 of 2 limits met in the longest resistor-drift calculation. The previous divider met 1 of the same 2. Hardware timing is open. |
| Main, auxiliary and 24 V supplies on the current buy list | 100.0% | +0.0 points | 3 of 3 supplies have a one-unit source. |
| Mable return-gain adjustment at 1 kHz | 100.0% | +0.0 points | 4 of 4 modeled filter and bridge combinations reach the target with the nominal winding. First reported at CB-488. |
| Board positions with an exact part number in the project register | 64.6% | +0.0 points | 201 of 311 under the previous counting method, including wire lands. |
| Mute timer · 250 pF, two late edges | 100.0% | First report | 1 of 1 previously failing timing case now meets the 100 µs command limit in the model. |
| Effects-return transformer bench test | 0.0% | +0.0 points | 0 of 7 frequencies measured on a physical transformer. |
| Gate-voltage fault review | 100.0% | +0.0 points | 16 simulated voltage ramps, 8 open-output cases and 4 continuing-clock cases checked. |
| Screened U4 resistor pair | 100.0% | +0.0 points | 144 of 144 modeled supply cases met the limits. All 96 fault cases ran. |
| Current selected parts matched to mainland LCSC | 92.1% | +0.1 points | 70 of 76 part types have an exact mainland code, up from 69 of 75. |
| Current selected parts with enough mainland retail stock | 86.8% | +0.1 points | 66 of 76 types, up from 65 of 75. They cover 181 fitted pieces and 1,214 pieces at the store minimums. |
| Proposed surface-mount parts listed for JLCPCB assembly | 100.0% | +0.0 points | 3 of 3 manufacturer numbers. The driver, equalizer and two filter inductors were available for one circuit. |
| No-pedal effects-loop simulation | 100.0% | +0.0 points | 18 of 18 complete-circuit runs finished. The last case repeated at half the maximum time step. |
| Effects-transformer cabinet fit comparison | 100.0% | +0.0 points | All 8 front-row cases checked in FreeCAD. Two cleared the modeled bodies. |
| Proposed pedal-header pads | 100.0% | +0.0 points | 4 of 4 clear nearby copper. A 0.490 mm trial rule detected the limiting 0.478 mm gap. |
| Effects-return level simulation | 100.0% | +0.0 points | 12 of 12 simulations completed. All 6 full-level cases passed at 1 kHz. |
| Speaker-selector wiring | 100.0% | First report | 5 of 5 schematic paths checked. The physical switch awaits a loose-part test. |
| Transformer capture calculator | 100.0% | First report | 21 of 21 synthetic load and frequency pairs reproduced the known gain and phase. |
| Speaker overlay print scale | 100.0% | First report | 4 of 4 scale bars checked in the PDF. Speaker fit awaits a physical trial. |
| Board connection review | 100.0% | +0.0 points | 3 of 3 frozen boards checked by named net. |
| Expression-jack circuit cross-check | 100.0% | +0.0 points | 24 of 24 DC comparisons matched the independent circuit solver. |
| Full-pedal gain adjustment in simulation | 100.0% | +0.0 points | 8 of 8 component and supply cases had enough adjustment range. |
| Physical pedal calibration | 0.0% | +0.0 points | 0 of 1 prototype stages calibrated. |
| Loaded reverb signal simulation | 100.0% | +0.0 points | 92 of 92 cases at seven frequencies with the 560 Ω R616. All 92 earlier cases reproduced with 100 Ω. |
| Direct-driver shutdown and playing checks | 100.0% | +0.0 points | 28 of 28 simulations complete. All 12 playing tests passed. All 16 shutdown conditions ran to completion across CB-449 and CB-452. Supply reversal still occurred. |
| Instrument-frequency power sweep | 100.0% | +0.0 points | 1,725 of 1,725 small-signal readings complete on the three matched taps. |
| Precision-filter comparison | 100.0% | +0.0 points | 12 of 12 simulated conditions within ±0.50 dB through 15 kHz. 4 of 12 through 20 kHz. All 8 strong 20 kHz runs passed. |
| Plate-supply shutdown calculation | 100.0% | +0.0 points | 768 original-circuit and 576 switched-discharge cases completed. Closing only one path failed in all 384 such cases. |
| Additional board part numbers checked at mainland LCSC | 100.0% | First report | 7 of 7 checked across 13 positions. Three headers had loose stock. |
| Preamp starts followed through to full voltage | 100.0% | First report | 2 of 2 modeled starts reached 267.11 V and remained below the 450 mA winding trip. |
| Preamp regulator and safety-switch sourcing check | 100.0% | First report | 5 of 5 exact mainland listings checked. Four showed loose stock. |
| Parallel-bank cold-start charge checks | 100.0% | +0.0 points | 64 of 64 modeled starts passed both charge checks and the wait before the preamp request. |
| Physical capacitor shutdown check | 0.0% | +0.0 points | 0 of 1 low-voltage test circuits measured. |
| Journal illustrations | 100.0% | +0.0 points | 692 of 692 reading locations illustrated across 44 pages. The source audit found 257 distinct figures. |

T04 is signed off. All six rated mains cases and four distortion brackets are verified. T05 is active for the effects SEND/RETURN recovery circuit and rail-loss protection. [Model limits and interface sign-off](engineering/whole-amp/simulation/output-stage-review.html#t04). [Ordered plan](plans/renegade-working-prototype/tasks.md).

**CB-512 · Where does the clock output connect on the home mute fixture?** Clock leg 5 and timer leg 6 both go to the upper-right hole on the Adafruit carrier. The middle-right hole is unused on the clock and carries 3.3 V on each timer. The [pin map and wire list](docs/engineering-reader/prototype-checks.html#central-timer-wiring) cover all 17 chip legs and 12 passives. A powered test still has to measure each timer, and the separate mute test has to show conduction through both real switches. [Home fixture buy list](engineering/component-selection/current-build/current-buy-list.html#mute-bench).

**CB-511 · Can the loose transformer provide the expected voltage gain?** The [home reading sheet](engineering/component-selection/current-build/1608a-bench-parts.html#mable-readings) plays a 60-second 1 kHz tone and saves the low, high and repeat low readings with the sample, load, meter and terminal names. This removes the need for a separate sine generator for the first check if the home audio source can hold 100 mV RMS across 8–0. No sample readings yet.

**CB-510 · The panel reverb knob now sends a DC control voltage.** Leave the old Reverb JR4 connector and R609 empty. The low-voltage panel knob has a separate three-wire connection for the home test. Its 10 kΩ linear sample can be checked first with the existing DT9205A and no power. The final connector still needs a location and pin assignment after the board pause. [Home test](engineering/whole-amp/expression-control/panel-knob-home-test.html) · [Updated buy list](engineering/component-selection/current-build/current-buy-list.html#front-controls).

**CB-509 · Can we order the four tube-supply filter capacitors?** Hold C12, C13, C25 and C26. On the saved Power and Control board, adjacent Panasonic cases clear one another by 12.2 mm. Each case sits only 3.3–3.9 mm from a rectifier. Panasonic recommends 10 mm for heat spacing. The less expensive Faratronic uses different mounting holes. Use the [full-size paper cases](engineering/component-selection/power-film/results/cb509-capacitor-case-gauges.html) to check the power section before buying. [Board drawing, source dimensions and supplier links](engineering/component-selection/power-film/filter-bank-review.html).

**CB-508 · What still needs buying for the three frozen boards?** The following count predates the JR4 omission. See the [current FB-345 position check](engineering/whole-amp/design-review/index.html#parts). The board order covers 200 positions. Eighteen positions stay empty, including Reverb R609 from the old panel reverb circuit. Thirty-one still need a part, fit check or circuit decision. The loose preamp heater trial uses 24 × 100 kΩ with zero capacitors across the divider arms. The revised plate supply uses one pair of 56 µF Rubycons mounted for parallel wiring. R501 and R502 use the same two 220 kΩ discharge resistors in both versions. A bench with no speaker load can build an 8 Ω load around one Ohmite NHS100 8R F. Its free-air rating allows the 25 W test when the shop verifies heat and mounting. [Board purchase decisions](engineering/component-selection/current-build/current-buy-list.html#board-holds) · [Bench resistor and supplier](engineering/component-selection/current-build/current-buy-list.html#speaker-load).

**CB-506–507 · Can the revised power supply sustain 25 W?** The two 56 µF capacitors share the plate rail. The Mable effects driver uses the separate +15 V audio rail, so the earlier 8.800 mA plate load for the retired driver was removed. At 198 V / 50 Hz the revised model gave 24.996 W into 8 Ω at 4.797% distortion. At 108 V / 60 Hz it gave 24.988 W at 4.720%. The slow winding monitor stayed 12.105 mA and 11.631 mA below its trip, respectively. Both are sustained 1 kHz tests. The Mable sample price, loaded winding ratio and two physical mute times are still open. [Supply drawing and both results](engineering/whole-amp/simulation/mable-rated-speaker.html#cb506) · [Rubycon capacitors for the revised supply](engineering/component-selection/current-build/current-buy-list.html#parallel-bank).

**CB-505 · Playing through the Mable return with hot output copper.** On 198 V / 50 Hz mains with 21 kΩ bias adjustment and the 24-resistor heater divider, the original hot input setting gave 24.695 W. A 1.18% increase in external guitar input gave 25.001 W into 8 Ω at 4.902% distortion. The return trim stayed fixed. The slow power-transformer winding monitor had 1.204 mA left before its trip. This steady run uses the earlier series reservoir. The transformer and both mute-switch timings still need physical measurements. [Results and margin](engineering/whole-amp/simulation/mable-rated-speaker.html#cb505).

**CB-504 · Clean output through the Mable effects return.** The same 8.88158 mV peak guitar input delivered 25.045 W with the reference return and 24.726 W with the Mable circuit at 198 V / 50 Hz. Holding its trim fixed and raising only the guitar drive to 8.98450 mV peak gave 25.014 W at 4.777% distortion with the earlier copper and heater assumptions. For the separate physical mute test, a weak diode-bias supply let the model conduct current while failing to clamp the terminal voltage. The worksheet records both readings for each switch. [Playing-level report](engineering/whole-amp/simulation/mable-rated-speaker.html) · [Physical mute measurements](docs/engineering-reader/prototype-checks.html#ready-loss).

**CB-503 · Relay reset at low supply voltage.** The fixed U3 could need 4.862 V to release with only 4.75 V available. The adjustable carrier with one changed 10 kΩ resistor grade now passes both static limits. The worst calculated falling and rising thresholds are 4.5254 V and 4.7274 V. The previous 1 µs collapse was an imposed input. Test normal upstream power removal with the actual latch load. A shop can use a TI evaluation board. [Parts and prices](engineering/component-selection/current-build/current-buy-list.html#u3-reset-trial) · [Shop check](engineering/whole-amp/control-switching/relay-reset-bench.html) · [Journal](docs/design-journal/chapters/bottom-power-packaging.html#cb503).

**CB-502 · Two drive-channel capacitors and the spring mute parts.** Use two KEMET R76QF0470DQ00J 470 pF samples with straight 10 mm leads. For the next board revision, the proposed 1.40 mm holes and 2.30 mm pads leave 0.119 mm of insertion allowance at the tolerance limits. The tightest copper rule margin on the present layout is 0.383 mm. The 250 pF clean part at C2 still needs room for an axial body. The optional phase-splitter C22 sample uses a different 47 pF part. The old spring control resistor R609 has zero demand. D603 and D604 have a separate two-piece test order. [Capacitor fit and sources](engineering/component-selection/picofarad-caps/cb466-fit.html#cb502) · [Spring clamp pair](engineering/component-selection/current-build/current-buy-list.html#wet-clamp-samples).

**CB-501 · Power plug for the spring reverb board.** JR6 carries three supply rails, ground and a relay control wire. The order now includes one matching five-pin Molex header, one plain plug housing and five contacts. Check cable clearance and continuity during assembly. On the same board, the proposed 220 Ω tank-drive resistor exceeds its hot rating in the sustained 18 V RMS check. Keep that footprint open. One separately mounted Vishay 220 Ω, 3 W resistor passes the sizing check through 125 °C. Verify the mounting and temperature on the prototype. [Connector order](engineering/component-selection/current-build/current-buy-list.html#harness) · [Spring driver and resistor choice](engineering/component-selection/current-build/current-parts.html#spring-drive-capacitor). [Illustrated journal entry](docs/design-journal/chapters/01-packages-and-rating-coverage.html#cb501).

**CB-500 · Reusable effects-return transformer test load.** The original small-signal parts cannot carry the full return voltage. Two 100 kΩ Yageo axial resistors from the existing LCSC pack and one 2.7 nF KEMET film capacitor give one loose-winding load for both small-signal and powered sine tests. The component calculation covers 115 V RMS through 20 kHz. The sample winding and the assembled fixture remain unmeasured. The capacitor was listed at ¥7.28 before freight. [Circuit, ratings and equipment](engineering/component-selection/current-build/1608a-bench-parts.html#powered-mixer-load) · [Buy list](engineering/component-selection/current-build/current-buy-list.html#powered-load).

**Mable supplier history before the order · FB-256–259.** Mable confirmed the nameplate matches MATR0206, waived the Alibaba item card and will sell one sample. Mable acknowledged the Songjiang destination and reports 1–3 days of courier transit after dispatch. The supplier says a sales colleague will join the chat to quote the unit price, freight and delivered total in CNY and give the expected shipping date. The quote and date remain pending. Sales will also follow up on winding resistance and any 20 Hz open-circuit excitation record; no data has been supplied. [Quote request in English and Chinese](engineering/component-selection/current-build/1608a-bench-parts.html#mable-message).

**CB-499 · Heater-divider load at 25 W.** With hot windings and 108 V mains, the trial missed the power window at the original input setting. A 0.195% increase in input gave 25.012 W into 8 Ω at 4.826% distortion. The slow winding monitor has only 0.583 mA left below its 275 mA trip. Keep the loose trial and verify actual winding current before installation. [Matched output comparison](engineering/component-selection/heater-divider-rating/resistor-array.html#rated-output).

**CB-499 · Cold starts with the trial heater divider.** Both 14 s simulations reached 267.11 V. The 24-resistor divider added 0.582 mA at the regulated rail. It delayed the 95% point by 25 ms at 132 V and 38 ms at 198 V. Peak winding monitor readings were 334 and 267 mA against a 450 mA trip. The loose 3 V trial stays on the buy list. The two cold starts cover power-supply loading. Actual heater insulation during switching and local heat remain open. [Startup comparison](engineering/component-selection/heater-divider-rating/resistor-array.html#startup-load) · [Engineering journal](docs/design-journal/chapters/heater-reference-correction.html#cb499).

**CB-498 · Preamp heater insulation.** One failed resistor in the old divider could put nearly the full preamp supply across the tube insulation. A proposed divider uses six independent two-resistor strings in each half. All four single-resistor fault cases stayed below 180 V in the steady calculation. The closest result was 177.659 V. Next check the loose 3 V assembly. Actual switching, local heat, wiring and supply loading still need checks. [Drawing, readings and limits](engineering/component-selection/heater-divider-rating/resistor-array.html) · [Trial purchase](engineering/component-selection/current-build/current-buy-list.html#heater-divider) · [Engineering journal](docs/design-journal/chapters/heater-reference-correction.html#cb498-six-string-reference).

**CB-497 · Preamp heater-reference purchase.** Two Vishay RS00539K00FE73 resistors were sourced under CB-497 and are now on hold for a separately supported divider. Its capacitors and midpoint resistors come from existing packs. The 5 W parts clear the calculated 2.43 W opposite-leg fault at 125 °C ambient. Their leads and bodies do not fit the frozen board. The tubes’ heater-to-cathode voltage under fault still needs protection. [Heater parts and source](engineering/component-selection/current-build/current-buy-list.html#heater-divider).

**CB-497 · Keep the clean-panel fault off the pot tracks.** A proposed 680 nF capacitor and 10 MΩ return protect all three clean controls from sustained plate DC through a shorted tone capacitor. The rated 630 V film is already in the buy list. The startup and warm-short models still produced pulses. Prototype fit, leakage at temperature and panel pulse ratings are open. A loose 3 V replica checks the cold pulse without powering the amp. [Circuit and test](engineering/whole-amp/harness-integration/clean-tone-feed.html) · [Trial parts](engineering/component-selection/current-build/current-buy-list.html#clean-tone-trial).

**CB-496 · Check the filter without buying a powered driver.** The filter can be checked alone from a 15 V bench supply. The nominal outputs for a 1.000 V RMS input are 105.8, 105.7 and 91.7 mV RMS at low E, 1 kHz and 10 kHz. For the later powered test, a borrowed TI bridge and two spare 1 kΩ resistors reached the simulated 1 kHz mixer target at normal pedal level. A TI board purchase adds about ¥1,177 before charges. The first winding test uses a generator. No sample measurements yet. [Shop setup and evidence](engineering/whole-amp/simulation/return-swing-review.html#cb496) · [Current buy list](engineering/component-selection/current-build/current-buy-list.html#return-bridge).

**CB-495 · Simpler filter for the Mable return.** Try a single active filter after checking the actual winding. The nominal model tracked the original return within 0.29 dB from 43.65 Hz through 20 kHz. Strong signals at 1 kHz and 20 kHz met the original mixer limits. Measure the 1.5 nF and 820 pF timing capacitors. All four 2% limit combinations met the comparison through 20 kHz with the other parts fixed. The filter needs 12 parts. The combined filter and bridge order uses 18 mainland part types plus two Mouser output capacitors. Carrier, actual winding and mute timing remain open. [Circuit drawing and response](engineering/whole-amp/simulation/return-swing-review.html#cb495) · [Parts, suppliers and order files](engineering/component-selection/current-build/current-buy-list.html#filter-trials).

**CB-494 · Effects-return test purchases and footswitch.** The first test uses one Mable sample and the two existing mixer-load parts. The wiring sheet gives the terminal names, the 0.100 V RMS stimulus and a bilingual shop request. The later powered driver has seven sourced lines, including the switching bridge, filter amplifier and both chokes. A stock TI evaluation board has twice the planned voltage gain. Check its measured output before attaching the transformer. The rear footswitch jack and two-button pedal have sample sources. Confirm the connector and contact wiring before purchase. [Current buy list](engineering/component-selection/current-build/current-buy-list.html#return-bridge) · [Mable test drawing](engineering/component-selection/current-build/1608a-bench-parts.html#mable-first-test) · [Journal](docs/design-journal/chapters/composite-return-feasibility.html#cb494).

**CB-493 · Front panel and spring tank cable.** Four audio jacks and two panel buttons now have sources. The JR2 tank-input header and cable parts are on the buy list. Check one spare at JR3 because the return capacitor leaves only 0.34 mm nominal clearance. The ten pot and knob sets total US$37.55 before freight and tax. Confirm knob bore, panel fit and the clean volume pot’s DC fault rating before buying a set. The three boards remain paused. [Buy list and equipment](engineering/component-selection/current-build/current-buy-list.html) · [Journal and circuit drawings](docs/design-journal/chapters/composite-return-feasibility.html#cb493).

**CB-492 · Main and auxiliary power plus mains entry.** Tube-Town’s China cart quoted €256.05 for the Hammond 372JX alone, or €325.38 with the optional main speaker transformer, before local import charges. Check the cabinet-floor fit before ordering. The Triad VPT30-3330 and separate MEAN WELL LRS-50-24 have one-unit sources. The inlet, both fuse holders and carriers, exact mains selector quote route and three fuse trial values are in the order sheet. Service fuse ratings still need assembled-amp measurements. [Current power and entry shopping sheet](engineering/component-selection/current-build/current-buy-list.html#mains-power).

**CB-491 · Main speaker transformer.** Tube-Town lists a 35 W, 6.6 kΩ centre-tapped unit with separate 4, 8 and 16 Ω leads. One unit in the China cart was €124.33 by Express before Chinese import charges. Its case clears the reference speaker basket at the upper left. Verify actual mounting and distinguish the two lower taps before wiring the 4 Ω feedback lead. The Hammond 1650HA remains the circuit-model reference. Neither unit has been bought or tested. [China cart, alternatives and lead identification](engineering/component-selection/current-build/current-buy-list.html#speaker-transformer).

**CB-490 · Chassis tube and socket order.** Four 12AX7B tubes and one matched EL34-B pair have one-amp offers totaling US$93.94 before delivery. Mable’s basket accepted four nine-pin and two octal sockets for US$26.00. Check the delivered price, retainer fit and tube access. The internal 8 Ω speaker still needs a baffle fit check. The later 25 W electrical test can use the shop’s 8 Ω load. This adds no physical test result. [Tube and socket buy list](engineering/component-selection/current-build/current-buy-list.html#chassis).

**CB-489 · Remove old power supplies from the Mable order.** Four Main reservoir capacitors and twelve Power and Control components belonged to the PA340 high-voltage supply. Leave them off the transformer-driven prototype. Leave R35 empty too. It would bypass the protected preamp feed. Of the 51 frozen positions outside the order, 17 are covered by this decision. The other 34 include earlier holds and separate replacements. The JST two-pin load-return header and its cable end are now on the order. Treat the Phoenix five-pin charging connector as a trial pair. The fused startup model reached 84.66 A on its charging lead. Its continuous rating does not establish repeated-start duty. The four plate-filter capacitors still need a fit trial. [Power bank connectors](engineering/component-selection/current-build/current-buy-list.html#bank-harness) · [Old parts and preamp feed](engineering/component-selection/current-build/current-parts.html#former-pa-supply) · [Current count](engineering/component-selection/current-build/current-parts.html#board-coverage).

**CB-488 · Parts to set the pedal return level and parts that actually go on the boards.** The four low/high filter and bridge-gain cases need 5.773–7.731 kΩ at the lower leg. The fixture can reach 5.113–9.337 kΩ. The three fixed resistors and one trimmer are listed at mainland LCSC for the adjustable stage after the loose transformer test. Of 326 physical board footprints, 62 are solder points for wires, 14 are mounting holes and D209 stays empty. The order covers 197 of the remaining 249 positions. There are 52 outside the order, including 11 on Main. The old 201/311 measure has the same numerator as last time. No hardware sign-off. [Four parts for the gain check](engineering/component-selection/current-build/current-buy-list.html#return-gain) · [Each board and its remaining positions](engineering/component-selection/current-build/current-parts.html#board-coverage) · [Main wire connections](engineering/component-selection/current-build/current-buy-list.html#wire-lands).

**CB-487 · Spring drive and inter-board audio.** Five more board positions have exact purchase parts. One KNSCHA 224CL0045 serves the spring input, and four Phoenix headers serve the two cables between Main and Reverb. The cable order adds four screw plugs. JR4’s former audio knob connection is superseded by a DC control and awaits its new pin map. Treat U5 and U7 as bench samples. The three boards stay paused. The board and socket-position order now covers 199 parts under 73 part numbers. [Current buy list](engineering/component-selection/current-build/current-buy-list.html) · [C603 drawing and circuit voltage](engineering/component-selection/current-build/current-parts.html#spring-drive-capacitor).

**Effects-return mute checkout · 5 December.** A clock fault calls for mute within 100 µs. Measure the current in both audio switches to show when they actually close. The central clock and timers can be tried on 3.3 V while the transformer quote is pending. Their nominal readings are 21.60 µs between clock edges and 25.28 µs from the last edge to timer expiry. Test the complete shunts separately from the central-only trial. A third stray pulse exceeds the open-wire command limit in the model. Making the timer short enough to cover that fault would also allow false muting in normal play. [Bench connections and scope checks](docs/engineering-reader/prototype-checks.html#ready-loss) · [Parts by test](engineering/component-selection/current-build/current-buy-list.html#mute-bench) · [Calculation](engineering/whole-amp/aux-supply/results/return-mute-bench-interface.json).

**Current buy list, 5 December (FB-251).** The first loose transformer test uses one 49.9 kΩ resistor and one 2.7 nF capacitor in parallel. If both are on hand, use them. Otherwise the two mainland LCSC packs contain 21 pieces. The 200 kΩ and 2.74 kΩ resistors are for the optional filter comparison. The board and socket-mounted parts list covers 201 fitted parts under 75 manufacturer numbers. The effects chips, divider resistors and capacitors add 28 purchase positions. Six standard 3.30 MΩ Vishay parts cost US$1.98 before freight and tax. In the calibrated Mable model, both no-pedal limit cases reach the 1 kHz spring-on mixer range. [Check the two channels against the pedal reference](engineering/component-selection/current-build/current-parts.html#loaded-divider). The removable socket hardware has its own two pack lines. Six current footprints use the TE hole size. U901 needs a fit check after the layout pause. [Buffer parts and socket order](engineering/component-selection/current-build/current-buy-list.html#ic-sockets). Twelve added diodes require nine more purchased pieces. [Diode positions and ratings](engineering/component-selection/current-build/current-parts.html#aux-diodes). For the rear panel, two CLIFF CL1130A sockets serve SEND and SPEAKER. Two CL1160A jacks serve guitar INPUT and effects RETURN. The SCHURTER speaker selector is listed at ¥98.41 before shipping. [Panel parts and suppliers](engineering/component-selection/current-build/current-buy-list.html#panel-audio). The six switch and effects headers use four of those numbers. Their cable ends need six housings and 16 contacts under six separate order codes. [Shopping sheet, equipment and supplier links](engineering/component-selection/current-build/current-buy-list.html). [Switch and effects wiring](engineering/component-selection/current-build/current-buy-list.html#harness). Mable confirmed Shenzhen production. Its single-unit quote, dimensions and winding records are pending. [Bilingual freight quote request for Shanghai](engineering/component-selection/current-build/1608a-bench-parts.html#mable-message).

**Parts and equipment for the next physical test (FB-247).** The owner confirmed that Mable Audio made the cabinet. The MATR0206 half winding meets the modeled driver power limit with 100 mH assumed. Mable reports Shenzhen production. Its actual 20 Hz excitation, reverse gain and fit remain open. The Chinese AL-AT31 has a US$10 single-sample offer. Choose one test transformer. [Open the transformer buy link, fixture BOM and equipment list](engineering/component-selection/current-build/1608a-bench-parts.html#buy). [Download the test shopping list](engineering/component-selection/current-build/1608a-test-bom.csv).

**Mable return at normal playing level.** The modeled 1 kHz mixer signal tops out at 112.84 V peak with the existing gain control. The lower target is 127.46 V peak. A 4.99 kΩ fixed resistor plus the existing trimmer set near 1.68 kΩ gives a bench starting point. [Gain calculation and limits](engineering/whole-amp/simulation/return-swing-review.html#mable-gain).

**Next milestone · Finish the effects SEND/RETURN (T05).** The owner ordered one MATR0206 on 8 December (FB-266) and confirmed receipt on 14 December (FB-333). Check the sample markings before the [loaded 1 kHz test](engineering/component-selection/current-build/1608a-bench-parts.html#mable-readings). Use the wider worksheet if it can change the circuit choice. The mute timer can be checked separately. At 250 pF with the clock-enable lead open and two late edges, the revised circuit removed permission in 98.321 µs against 100 µs. The earlier result was 102.909 µs. Three late edges still miss. Measure the actual edge count, permission removal and both switches’ closure on the low-voltage fixture. The three boards remain on hold. [Revised mute-timer check](engineering/whole-amp/aux-supply/return-gate-timer-replay.html) · [Transformer choices and limits](engineering/component-selection/current-build/1608a-bench-parts.html#china-options) · [Spring tank shell check using the meter on hand](docs/engineering-reader/prototype-checks.html#tank-shell-meter) · [Speaker mounting overlay](engineering/whole-amp/mechanical/review/speaker-adapter-fit.html).

**CB-483 · Three more headers are stocked. Two power resistors on the drawing have been superseded.** Seven additional board part numbers cover 13 positions. Mainland LCSC had loose stock for all three headers, zero for the two signal-resistor numbers and no confirmed listing for the two original power resistors. A shorted R801 left the frozen U4 feed at 17.81 A initial current in the comparison. The later equal pair reached 7.77 A under the same conditions. [Sources by board position](engineering/component-selection/current-build/additional-board-parts.html#cb483) · [Fault current and resistor energy](engineering/component-selection/current-build/additional-board-parts.html#feed-fault).

**CB-482 · Keep the existing 450 mA transformer trip and 680 Ω preamp resistor for the fixture.** Adding the two pass transistors and their gate circuits lowered the highest calibrated reading at 132 V to 334 mA with either capacitor bank. At 198 V the parallel-bank run reached 267 mA. Both long runs reached the 267.11 V preamp setting. A separate failure of both gate references can exceed the regulator’s 40 V input-to-output limit before the transformer monitor acts. Check local turn-on voltages and currents. Four of five named semiconductor parts had loose mainland stock. [Start traces and circuit](engineering/whole-amp/simulation/preamp-start-pass.html#cb482) · [Exact mainland part numbers](engineering/component-selection/current-build/preamp-regulator-parts.html#cb482).

**CB-481 · Two 600 V capacitors in parallel pass the charging checks.** Two 56 µF cans store 112 µF across the full plate supply. All 64 cold-start cases passed both charge decisions and the preamp wait. The highest modeled bank voltage was 479.04 V. At 132 V, the simplified regulator produced a shutdown demand 38.6–45.8 ms after preamp connection with the original bank and 45.7–45.8 ms with the parallel bank. The calibrated one-cycle current exceeded the 0.450 A threshold. Playing ripple, residual-charge detection and 40 mm cover clearance remain open. [Cold-start results](engineering/whole-amp/simulation/parallel-reservoir-start.html#cb481) · [Rubycon sample fit and source](engineering/component-selection/current-build/full-rail-capacitor-samples.html).

**CB-480 · Drop the switched 18 kΩ discharge paths.** The two regulator bias strings supply active devices. Keep their connections. With the regulator and guard modeled, the lower plate capacitor crossed zero at 5.576 s while the bank still held 179.54 V. Both switched paths working still allowed reversal. [Regulator circuit and fault curves](engineering/whole-amp/simulation/reservoir-screen-drains.html#cb480).

**CB-479 · Film parts for the 10 V replica.** Five 10 µF parts and ten 1 µF parts make the three nonpolar groups. LCSC showed stock in Guangdong. These are fixture parts. [Part numbers and wiring](engineering/component-selection/current-build/reservoir-replica-parts.html#cb479).

**CB-478 · The plate bank can drive one capacitor backwards at shutdown.** With both 220 kΩ bleeders healthy, one lower section crossed zero after 18.30 s in a modeled corner. Keep the voltage-sharing resistors. A switched 18 kΩ path on each section kept both polarities correct when both closed. Either path closing alone failed. The original 246/330 kΩ screen loads approximate regulator currents. Check the 10 V replica with unequal nonpolar capacitors. [Circuit and discharge graphs](engineering/component-selection/current-build/reservoir-balance-hot.html#cb478).

**CB-477 · One failed mute timer can hide a loss of its clock.** Passing the clock through both isolated switch supplies lets the surviving timer detect either loss. With two extra clock pulses, the latest timer expiry is 83.47 µs against a 100 µs mute-command limit. The branch has 3.76 µA of calculated current margin. Measure it and the actual gate response. [Fixture and timing study](engineering/whole-amp/aux-supply/return-series-echo.html#cb477).

**CB-476 · Hold the two 27 V spring-mute diodes for the combined fault check.** LCSC has sample parts. Their hot leakage and repeated-pulse heating are unqualified. The 560 Ω resistor limits the spring capacitor discharge. The relay also sees the charge stored directly at its contact. Keep the Vishay pair as the bench reference. [Circuit, fault waveform and mainland sample parts](engineering/component-selection/current-build/wet-clamps.html#cb476).

**CB-475 · Spring-send divider remains an import.** Thirty exact mainland listings for 1.37 MΩ, 1% axial resistors had zero loose stock at both warehouses. Keep Vishay MBB02070C1374FC100 and check the Mouser delivery date. [Dated results and pulse limits](engineering/component-selection/current-build/r601-mainland.html#cb475).

**CB-474 · Stocked high-voltage shunts.** Two Vishay VR37000001005JR500 resistors fit R24 and R43. At 500 V each uses 27.2 mW against the 323.5 mW hot allowance. The largest speaker-level change over the simulated resistance limits was 0.0105 dB. [Fit, curves and mainland source](engineering/component-selection/current-build/ten-megohm-shunts.html#cb474).

**CB-473 · Full toe with the panel reverb down.** Adjusting the wet amplifier feedback to 224.47 kΩ matched the original full-panel gain within 0.014% at 1 kHz in two room-temperature simulations. The fixed adjustment shifted with temperature. Match the two outputs at operating temperature on the low-voltage fixture. [Wiring, source parts and bench procedure](engineering/whole-amp/expression-control/panel-wet-calibration.html#cb473).

**CB-472 · Stocked spring mute resistor.** The Yageo FMP200JR-52-560R can carry the modeled fault current at R616. Check the formed sample for clearance and temperature under the cover. [Part, test results and drawing](engineering/component-selection/current-build/r616-mainland.html#cb472).

**CB-471 · Reverb pedal with the corrected relay resistor.** The pedal study still used the 100 Ω resistor. Changing only R616 to the selected 560 Ω part altered the spring signal at the speaker by less than 0.008 dB across all 92 simulated cases. Full pedal travel still needs to be checked against full panel reverb. [Results by frequency](engineering/whole-amp/expression-control/expression-output-resistor.html#cb471).

**CB-470 · Recorder at SEND.** At full drive, the recorder reduced the 1 kHz level at SEND by 0.0865 dB. The speaker change was below the simulation repeat difference. All 18 full-circuit playing cases finished. [Measurements and comparison graph](engineering/whole-amp/simulation/return-swing-review.html#cb470).

**CB-469 · Loose-transformer loss.** Two channels and five captures per condition measure input and load watts with uncertainty. The worksheet enclosed the known loss in all 21 synthetic examples. Bench readings remain open. [Worksheet and test conditions](docs/engineering-reader/prototype-checks.html#cb469).

**CB-468 · Purchase from the later circuit.** The three frozen boards include parts that the electrical review changed. Keep two 220 kΩ reservoir resistors. The revised heater and relay circuits have separate purchasing decisions. [Current one-amp selection and holds](engineering/component-selection/current-build/current-parts.html#cb468).

**CB-467 · Check the effects-return transformer at idle.** The proposed bridge can send steady current through the winding. Adding a capacitor can boost a low guitar note. On the prototype, check the loose winding first and measure the connected driver’s differential DC offset before selecting a capacitor. [Results and response curves](engineering/whole-amp/simulation/return-swing-review.html#cb467).

**CB-466 · Main tone capacitor fit.** The Dersonic sample needs formed leads for C9 and C15 and up to 18.5 mm above Main. Both positions still need a physical fit check. [Drawing and alternate part](engineering/component-selection/picofarad-caps/cb466-fit.html).

**CB-465 · Buy the Rubycon capacitor for C214.** Rubycon 50YXJ22M5X11 matches the nominal 2 mm hole pitch and 22 µF, 50 V requirement. LCSC C432364 showed 59,050 loose units in Guangdong, minimum ten. The 49 stocked lines require 934 loose pieces to fit 140. All 49 had enough stock for those pack sizes. Confirm regulator response on the prototype. [One-amp pack sheet](engineering/component-selection/current-build/retail-packs.html) · [Part selection](engineering/component-selection/current-build/current-parts.html#cb465).

**CB-464 · Correct the earlier shopping list.** The drawing calls for a 22 µF Panasonic at C214. CB-465 selected the Rubycon for purchasing. R601 takes a 1.37 MΩ Vishay to set spring drive. The frozen Reverb footprint still names the old 1 MΩ part. At CB-464 the other 147 positions still carried their original selections. CB-468 supersedes that result. [Current purchase list, circuit checks and source drawings](engineering/component-selection/current-build/current-parts.html#cb464).

**CB-463 · Four small capacitors still need a part that fits.** The four positions call for 630 V film parts on 10 mm centers. The locally stocked 470 pF candidate has 5.08 mm leads. At C22 the exact 47 pF, 1 kV candidate is ceramic. The four capacitor positions remain open. [Operating voltages, component drawings and lead spacing](engineering/component-selection/picofarad-caps/review.html#cb463).

**CB-462 · Measure voltage across the loose winding.** With the 2.74 kΩ load at 5 kHz, the model gives just 10.89 mV across the winding from a 100 mV open-circuit source. Set drive by the measured winding voltage and correct the shunt current for the voltage probe. All 21 synthetic cases passed. The first measurement still needs an identified loose 1608A. [Instrument connections and calculation](docs/engineering-reader/prototype-checks.html#cb462).

**CB-461 / FB-245 · Mainland LCSC purchasing.** Use szlcsc.com as the preferred parts source. The 600R-1 base record had a checked mainland item page for all 52 selections. The current three-board buying list above supersedes those quantities. On 4 December, Guangdong and Jiangsu showed enough parts for 48 lines. The four shortages cover eight circuit positions. The LCSC site also offers R616 through Waldom in reel packing. Vishay specifies the same body and leads. The minimum is ten pieces and delivery needs confirmation. All four now have DigiKey order numbers. Check the cart before combining them with other items. The RMB order minimum is ¥300. The separate candidate check found five of seven items stocked, including the bridge chip and the gain trimmer. JLCPCB separately listed enough of the exact bridge chip, equalizer and two filter chokes for one return circuit. [Assembly stock and packages](engineering/component-selection/evidence/mainland-parts.html#assembly). LCSC showed zero speaker switches. DigiKey lists the exact SCHURTER under 486-3645-ND and the Hammond 1608A under HM4113-ND. Combined delivery remains unconfirmed. [Selected parts and shortages](engineering/component-selection/evidence/selected-mainland-bom.html) · [Candidate parts, order sizes and C-codes](engineering/component-selection/evidence/mainland-parts.html#cb461).

**CB-460 · Cabinet space for the effects-return transformer.** The extra Hammond 1608A clears two of eight front-floor cases in the solid model. Both use the 10-inch speaker and place the part beside the mains transformer. The better orientation gives just 6.18 mm to each neighboring envelope. Lead space, mounting hardware and magnetic hum still need a check. [Cabinet drawing and fit comparison](engineering/whole-amp/mechanical/review/effects-transformer-floor.html#cb460).

**CB-459 · Exact effects-transformer sample.** DigiKey China lists the Hammond 1608A under HM4113-ND. Its China channel imports the part. The manufacturer gives forward loaded curves and open-winding data. No reverse measurement with the project loads is on file. [Sample identification and supply](engineering/component-selection/evidence/driver-comparison.html#cb459).

**CB-458 · Playing through the effects loop with no pedal.** With the RETURN jack empty, its switch still feeds the guitar through the return amplifier. At 1 kHz, all 11 matched comparisons so far put speaker level within 0.029 dB of the original circuit. The last full-volume drive case with the recorder on SEND has no complete 96 ms result. A separate replay gave 28.78 V peak at the mixer return. The replay matched that voltage in two available control cases within 0.001 dB. [Signal path and levels](engineering/whole-amp/simulation/return-swing-review.html#cb458).

**CB-457 · The pedal connectors on the proposed four-layer board.** A 1.50 mm land clears the existing wiring at all four pins. JST recommends a finished hole of 0.80–0.85 mm on this board material. The ordinary shop tolerance cannot hold that range. Obtain the finished-hole and thickness limits for either layer count, then verify a sample. All three boards remain paused. [Pad comparison and fit requirements](engineering/whole-amp/three-board-layout/layout.html#cb457).

**CB-456 · Speaker load selector.** SCHURTER 0033.4032 carries the 4, 8 and 16 Ω markings. The purchased switch uses lug 5 for the speaker tip. The schematic uses S3 pin 3 for that connection. Feedback stays on the 4 Ω tap in all positions. The exact part is cataloged by LCSC. Sample continuity, assembled fit, contact heating and a mainland delivery quote remain open. [Rear-view wiring drawing and current checks](engineering/whole-amp/simulation/output-stage-review.html#cb456).

**CB-455 · Effects-return level.** Production gain spread can put the pedal return outside its 1 kHz target. With the proposed level adjustment before the equalizer, six simulated assemblies/settings produced 132.245–132.250 V peak, within the original 127.462–137.212 V range. T05 still needs an identified loose winding and the driver’s loaded startup, muting and shutdown checks. [Circuit, results and calibration](engineering/whole-amp/simulation/return-swing-review.html#cb455).

**CB-454 · Two-channel transformer captures.** The effects-return bench worksheet needs both voltage gain and phase. The new tool corrects channel gain and timing from a same-source calibration. All 21 synthetic load and frequency pairs passed. Capture equipment and an identified 1608A still need to be available for the physical test. [Procedure and calculator](docs/engineering-reader/prototype-checks.html#cb454).

**CB-453 · Speaker adapter and rear clearance.** The 8 Ω Ragin Cajun leaves 6.6 mm of radial gap inside the received opening. A 6 mm ring and the two published driver depths give rear projections of 102.5 and 115.2 mm. The bolt-pattern overlay uses the cabinet measurements. The adapter holes, actual driver revision, gasket, wiring and clearance to the closed cabinet still need a physical fit check. [Speaker fit brief and two full-size sheets](engineering/whole-amp/mechanical/review/speaker-adapter-fit.html#cb453).

**CB-452 · PA340 shutdown retry.** The missing five-second power-loss case completed at three time steps. The local supply pins reversed 1.063 s after loss. The model had left its normal operating range by about 124 ms. The direct-driver protection still needs a physical test. The next T05 transformer check measures gain, phase and current on the loose winding. [Simulation and limits](engineering/whole-amp/simulation/return-swing-review.html#cb452) · [Transformer fixture](docs/engineering-reader/prototype-checks.html#winding-current).

**CB-451 · Four-layer feasibility.** Main has 19 ground and 97 other connections left to route. Power and Control has 19 ground and 36 other, including 24 on high-voltage nets with a 5.5 mm spacing rule. Reverb is fully routed. Consider a Power and Control trial after the board hold. The named Chinese fabrication stack preserves 70 µm outer copper. Four existing connector-pad rings need correction on either layer count for this supplier. [Illustrated review, dimensions and supplier data](engineering/whole-amp/three-board-layout/layout.html#cb451) · [Five-pass decision](plans/four-layer-amp-feasibility/final.md).

**CB-450 · Reverb expression pedal.** The pedal replaces the panel knob in EXPRESSION. Full toe calls for full reverb even with the knob at zero. At 1 kHz a broken sleeve at mid-travel left 89.46% of full wet output in the simple analog circuit. Take the circuit that checks ring and tip to the low-voltage fixture. Check actual heel, toe, unplugging, loss of supply and the footswitch override. T07 has independent circuit evidence. T05 still awaits the loose-transformer bench test. [Pedal circuit and loaded signal](engineering/whole-amp/expression-control/expression-review.html#cb450) · [Prototype checks](docs/engineering-reader/prototype-checks.html#expression-pedal).

**CB-449 · Power-down of the direct pedal-return driver.** More stored charge delayed reversal of the PA340 supply pins in the model. The two passive storage trials reversed after 1.36 and 1.81 seconds. Set those parts aside. The direct driver still needs verified shutdown protection. The loose-transformer bench check now measures winding current and absorbed power as well as voltage gain. [Shutdown test](engineering/whole-amp/simulation/return-swing-review.html#cb449) · [Winding current fixture](docs/engineering-reader/prototype-checks.html#winding-current).

**CB-448 · Guitar tone and occasional bass use.** The owner accepts bass tone loss. Use low-tuned, standard and extended-range guitars for design decisions. The survey covers pickup data, 33 direct guitar recordings and 30 bass notes. The electrical model covers 575 frequencies on each of the three matched loads. The actual cabinet and clean power at low guitar notes still need testing. [Survey and test bands](engineering/whole-amp/simulation/instrument-pickup-power.html#test) · [Prototype procedure](docs/engineering-reader/prototype-checks.html#instrument-power).

**CB-447 · Spring reverb and the dry guitar signal.** The fixed 93.2 pF filter held the half-decibel comparison through 15 kHz in six of six simulated part sets with reverb on and in six of six with it off. The next T05 hardware check is the loose effects-return transformer with a known load. [Reverb-on and reverb-off results](engineering/whole-amp/simulation/return-swing-review.html#cb447).

**CB-446 · Guitar-band response.** In six selected parts combinations, the fixed 93.2 pF build using measured parts held the half-decibel band through 15 kHz in all six cases. The ordinary 91 pF build missed in three of six cases by 5 kHz. Try the measured fixed parts with the actual winding. All 12 precision-filter cases stayed within ±0.50 dB of the original effects return through 15 kHz. The first miss occurred at 15.73 kHz. The ±0.50 dB limit at 20 kHz was an engineering comparison. Keep reporting treble and checking overload at 20 kHz. The winding and protection tests remain open. [Tone and overload checks](engineering/whole-amp/simulation/return-swing-review.html#return-musical-band-decision).

**CB-445 · Effects-return transformer.** The manufacturer drives the high-voltage winding. The Renegade drives the 16 Ω winding. Two models gave the same 20 kHz forward phase and low-side 1 kHz impedance. With the Renegade load, one needed roughly twice the drive voltage of the other. Both missed other manufacturer readings. First measure voltage ratio and phase at 20 kHz on the loose transformer with 2.74 kΩ across the high winding. [Comparison](engineering/whole-amp/simulation/return-swing-review.html#cb445) · [Bench worksheet](docs/engineering-reader/prototype-checks.html#loaded-effects-winding).

**CB-444 · Direct effects-return driver.** The PA340 passed six playing tests. When external power failed in the simulation, the local positive supply fell below the negative supply. Review power-down before selecting the direct driver. [Test circuit and results](engineering/whole-amp/simulation/return-swing-review.html#cb444) · [Candidate parts and price records](engineering/component-selection/evidence/driver-comparison.html#cb444).

**Placement when board work resumes.** Keep the parts for each circuit stage together. Trace the stage and its return path on a marked board view before routing. [Three-board placement review](engineering/whole-amp/three-board-layout/layout.html#functional-placement).

**CB-443 · Lower-level pedal return.** Lowering the signal by 12:1 at the dry/spring split can preserve the modeled clean mix. Under hard clipping the ideal amplifier after the mixer still needed 226.44 V peak-to-peak in the tested case. A constant gain from the pedal buffer changed the clipped waveform. No revised driver has been selected. Compare measured effects-winding response and a practical driver before changing the approved loop or the build BOM. [Gain and headroom comparison](engineering/whole-amp/simulation/return-swing-review.html#cb443) · [Loose-winding test](docs/engineering-reader/prototype-checks.html#loaded-effects-winding).

**CB-442 · Precision equalizer.** All eight direct full-level 20 kHz runs on the two limiting precision assemblies met the JR1 voltage window. The smallest margin was 0.454 V. All four exceeded the full-band ±0.50 dB requirement. At 16 kHz one of twelve conditions missed by 0.0143 dB. Through 5 kHz the largest sampled difference was 0.1315 dB. Two direct Gibson SG recordings contained partials near 16.1 kHz at 83–84 dB below their strongest early partials. The electric speaker choice and the full-level electrical limits are separate decisions. [Temperature and frequency comparison](engineering/whole-amp/simulation/return-swing-review.html#cb442).

**CB-441 · Effects-return component tolerance.** The proposed pedal-return filter has to restore a pedal signal to the tube mixer at JR1. The nominal circuit passed. With the closest fixed capacitor choice, 93.2 pF, direct runs spanned 114.81–144.87 V peak at 20 kHz against a 124.67–134.04 V window. All eight low- and mid-frequency runs passed. Four individually trimmed cases also missed at 20 kHz under independent temperature drift. Keep the fixed filter out of the build BOM and test a less sensitive circuit with the loaded winding. T05 remains active. [Circuit, graph and acceptance table](engineering/whole-amp/simulation/return-swing-review.html#cb441) · [Illustrated journal](docs/design-journal/chapters/composite-return-feasibility.html#cb441).

**CB-440 · Verify residual output-stage voltage.** The existing preamp discharge monitors cannot see charge on an individual EL34 plate-bank capacitor. Two separately wired sets of pickups blocked all 210 charged single-fault cases. A shared broken screen pickup allowed closure with 60 V present in the model. 6 of 6 mains conditions met the 25 W clean-power and calibrated winding-current criteria with all eight residual-voltage pickups connected. The smallest slow-current margin was 0.457 mA at 108 V mains. The next physical T05 evidence is the effects-return fault-to-mute capture on the isolated low-voltage fixture. The board hold continues. [CB-440 review](engineering/whole-amp/simulation/output-bias-review.html#cb440) · [T05 fixture](docs/engineering-reader/prototype-checks.html#wire-pulldowns).

**CB-439 · Independent EL34 startup bias.** The main transformer supplies both EL34 bias and high voltage. An independently powered 24 V converter with two series blocking junctions passed 72 healthy handoffs and rejected all six injected startup faults. Its control-supply feed passed 72 of 72 loaded cases. The T2 raw feed passed 70 of 72. Three seconds after the primary opened at 242 V mains, the hotter plate still had 64.74 V. The next qualification is independent primary-open and residual-voltage sensing, including the series-bank midpoint. Physical startup permission is open. [Report](engineering/whole-amp/simulation/output-bias-review.html#cb439) · [Journal](docs/design-journal/chapters/output-bias-feed.html#cb439).

**CB-438 · Verify the grid-bias reserve before startup.** The open reserve capacitor initially showed 37.29 V at 242 V mains. The metered pulse exposed it. The nominal 10 µF reserve passed all six lines and all five component or load faults were rejected. All 20 modeled startup sequences behaved as expected. All six loaded playback cases met the clean-power and winding criteria. The next decision is how to establish bias while independently isolating the EL34 plate and screen supplies, including residual charge. A capacitor opening during play also needs coverage. [Simulation and startup evidence](engineering/whole-amp/simulation/output-bias-review.html#cb438) · [Engineering journal](docs/design-journal/chapters/output-bias-feed.html#cb438).

**CB-437 · Hold the grid bias through shutdown.** A separate negative reservoir kept the hottest EL34 below the 25 W plate-mean screen in all 18 original bias-supply faults. In the first circuit a short in the new capacitor reached 46.51 W at 242 V. Placing 100 kΩ in its branch brought that case to 16.25 W. 6 of six service conditions met the matched 25 W, distortion and winding-permission checks. Review capacitor readiness, actual sensor loading and cold-start/restart sequencing before native integration. [Circuit, fault results and 25 W comparison](engineering/whole-amp/simulation/output-bias-review.html#cb437).

**CB-436 · Loss of EL34 grid bias.** The amp can heat both EL34s during silence if their common grid bias fails. Across 18 warm fault cases, the current detectors commanded shutdown after 81.4–1561.2 ms. The hottest tube exceeded the project’s 25 W, 100 ms mean plate-power screen in 18 of 18 current-command shutdowns and 12 of 18 with an ideal −30 V grid-bias command. The primary opened 20 ms after either command. Stored rail charge still fed the valves. Check a bias hold-up path isolated from the initiating fault, then startup and restart. The manufacturer’s allowable duration for this overload is unknown. [Fault traces and numerical checks](engineering/whole-amp/simulation/output-bias-review.html#cb436).

**CB-435 · Independent power-stage bias review.** R40 feeds the negative bias for both EL34s. A charged D7 short reached 24.40 W peak and 3.516 W settled mean. The original 1 W candidate is undersized for a sustained fault. The 10 W TE candidate clears the healthy peak and the sustained loads at 100 °C. Its body cannot fit the current footprint. Hot fault clearing and package integration remain open. [Circuit, fault traces and package](<engineering/component-selection/evidence/bias-resistor-screen/r40-review.html#cb435>). T05 still awaits physical evidence for the effects return.

**CB-434 · Effects-return control wires.** With 50 pF at the detector, a break before its divider cleared permission in 7.90 µs. With 50 pF also at an individual logic input, a break on that wire cleared permission in an estimated 11.29 µs. Both fit the modeled 16.88 µs remaining after two extra clock pulses. All 72 playing-supply cases passed at the revised 2.20 mA allocation. Measure the slow detector, accepted clock pulses and actual switch closure before T05 sign-off. [Illustrated circuit and results](engineering/whole-amp/simulation/return-swing-review.html#cb434).

**CB-433 · Independent timing-rail veto.** The proposed backed detector watches both the 3.3 V timing rail and the combined switch-health signal. It cleared permission in all 24 nominal fault transients. A miswired control remained enabled with its timing supply at zero. Measure actual capacitance, reverse current and gate closure before T05 sign-off. Keep all three boards paused. [Circuit and results](engineering/whole-amp/simulation/return-swing-review.html#cb433).

**CB-432 · Effects-return control power.** The timing circuit can draw from the raw auxiliary rail through 5.1 kΩ and a separate 3.3 V regulator. All 144 supply cases passed. The U5-fed trial drove U4 down to 12.944 V against a 13 V floor during simultaneous charging. The independent backed supervisor passed 40 of 40 modeled interruptions. Verify a loss of 3.3 V alone, backfeed between supplies and actual gate closure. Keep all three boards paused. [Supply and interruption tests](engineering/whole-amp/simulation/return-swing-review.html#cb432).

**CB-431 · Effects-return gate monitoring.** Two centrally powered analog monitors would pull the existing U5 regulator input below its 8 V requirement. The shorter clock keeps the modeled mute deadline with up to two extra pulses if all other delay fits 16.88 µs. Three late pulses can exceed the deadline. Measure the slow detector, accepted edges and gate action. Keep all three boards paused. [Operating conditions and results](engineering/whole-amp/simulation/return-swing-review.html#cb431). [Updated fixture](docs/engineering-reader/prototype-checks.html#ready-loss).

**CB-430 · Fault pulses on the effects-return clock.** In the timing model, clean clock loss met the 100 µs mute-command budget at all 32 corners. A single late pulse could delay the command to 108.60 µs. Two could delay it to 162.68 µs. The physical timing and brownout waveform are open. [Model and test](engineering/whole-amp/simulation/return-swing-review.html#cb430) · [Bench evidence required](docs/engineering-reader/prototype-checks.html#ready-loss). The three boards stay paused during the amp review.

**CB-428–429 · Effects-return protection.** The proposed isolated READY circuit draws at most 489 µA per gate supply, including an empty bypass capacitor. If its returned clock stops, the candidate timer requests mute within 54.53 µs in the modeled loss cases. Adding 1.5 pF at each floating node leaves 1.742 V of margin at the 20 kHz receiver. All three capacitance comparisons met the signal and numerical limits. T05 remains active. Check the voltage monitor’s slow-ramp delay, time to actual gate closure, and whether a collapsing sender can emit false clock edges. Physical transformer and J4 contact measurements remain open. [Protection and audio tests](engineering/whole-amp/simulation/return-swing-review.html#cb428). FB-226/227 revised the [journal narrative](docs/design-journal/chapters/composite-return-feasibility.html#cb427) and [calculation entry](docs/design-journal/calculations/pa-feed-negative-budget.html#cb427) to explain the player’s problem and the system before the fix.

**CB-423–427 · Playing pedal, return-driver cost and physical checks.** Restoring a muted effects return at a bridge-command zero reduced first-cycle speaker error to about 1.2 V, against about 5.0 V at a crest. A separate 1.35 V peak pedal test found 13.64–22.71 V peak on removal and 20.76–20.99 V peak on insertion, inside the matched continuous-play peak of about 23.2 V. The loudness of a plug event, actual contact order and hot driver behavior are open. The 1608A effects-return route has CNY 1,319.51 plus US$5.98 in priced parts. The direct PA340CC costs CNY 107.61 for the chip alone and still has a supply-loss fault. Both subtotals exclude support parts. Keep T05 active. Before selecting a costly winding or designing an automatic jack mute, compare the actual 1608A impedance and phase and record the loose J4 contacts in both directions. Independent electrical work can continue on the 20 kHz shunt leakage requirement at operating temperature and the isolated READY load against its supply budget. Keep the three boards paused. [Sustained note](engineering/whole-amp/simulation/return-swing-review.html#cb423) · [Driver prices](engineering/component-selection/evidence/driver-comparison.html#cb424) · [Full-level plug test](engineering/whole-amp/simulation/return-swing-review.html#cb427) · [Winding and jack fixtures](docs/engineering-reader/prototype-checks.html#loose-j4).

**CB-419–422 · Pedal connection and bridge restart.** Bridge mute alone suppressed the insertion pulse while asserted. With ±10 mV of pedal DC, releasing the bridge 1 ms after contact gave about 9 V peak into 8 Ω. Waiting 1.0 s reduced the modeled peak to about 0.225 V and 2.4 s reduced it to about 17.8 mV. Both gap and overlap still gave multi-volt pulses without mute during connection and removal. Apply a sustained pedal signal at several phases when restoring the bridge. Measure pulse height, energy and return-to-play time. The selected J4 jack provides no verified advance control. The release sequence, physical jack timing and actual driver behavior remain open. Keep all three boards paused. [Bridge mute and contacts](engineering/whole-amp/simulation/return-swing-review.html#cb419) · [Effects of the wait](engineering/whole-amp/simulation/return-swing-review.html#cb422).

**CB-418 · Pedal mute release.** The terminal-charge representation completed the release traces. With ±10 mV pedal DC the 1 ms release produced about 19 V peak into the modeled 8 Ω load, versus about 6 V without muting. Keep this release sequence out of the design. [Release results and model limits](engineering/whole-amp/simulation/return-swing-review.html#cb418).

**CB-417 · Mute during insertion.** With both shunts engaged before contact, the ±10 mV pedal cases stayed within 5.63 mV at the speaker. All three release cases stopped before the original-model observation window finished. [Held-state results and failed release runs](engineering/whole-amp/simulation/return-swing-review.html#cb417).

**CB-415–416 · Pedal input and plug transfer.** All three 91 pF switching cases passed from the specified 1.35 V peak pedal source. The 82 pF control fell below target. The earlier 1.52 V value belongs to the bridge command. With zero audio and ±10 mV pedal DC, jack insertion produced −5.901 and +6.186 V peak into 8 Ω. Continue with contact sequencing, actual hot leakage and gate-supply timing. [Pedal-source results](engineering/whole-amp/simulation/return-swing-review.html#cb415) · [Plug-in results](engineering/whole-amp/simulation/return-swing-review.html#cb416).

**CB-414 · Low-bias audio.** All four loaded audio cases passed at both time steps. At −15.75 V gate bias, the extra 675 kΩ across each JFET left 126.698 V peak at JR1 against a 124.670 V floor. The candidate still needs a slow-ramp timing bound and hot leakage evidence. [Audio comparisons](engineering/whole-amp/simulation/return-swing-review.html#cb414) · [Physical check conditions](docs/engineering-reader/prototype-checks.html#effects-mute-supplies).

**CB-411–413 · Effects-return detector and floating supplies.** The revised 5 V detector supply passed 40 of 40 interruptions at both time steps. A commanded mute passed all six independent gate-supply loss cases. The trial local detector can arm 78.4 mV below the minimum healthy rail. Its published delay uses a faster input edge. T05 remains active for lower-bias audio, leakage and end-to-end timing. [Detector supply](engineering/whole-amp/simulation/return-swing-review.html#cb411) · [Receiver and fault-detector limits](engineering/whole-amp/simulation/return-swing-review.html#cb412).

**CB-407–410 · Effects-return mute supplies.** A 39 kΩ permission pull-up passed all 16 source-loss and rearm cases. The 5.1 kΩ trial stayed muted in two cases. All 216 raw-supply load cases passed, with only 3.27 mV above the 16 V floor at the worst corner. The ROHM 150 V rectifier passed all six isolated gate-supply cases. T05 is active. [Control and charger results](engineering/whole-amp/simulation/return-swing-review.html#cb407) · [Gate-supply comparison](engineering/whole-amp/simulation/return-swing-review.html#cb410).

**CB-404–406 · Playing faults and gate bias.** The revised timing passed 16 of 16 powered playing faults. The worst JR1 residual was 0.1536 V against 1.00 V. The 2:1 gate-supply winding missed the 350 ns sample window. A 1:1 Würth 750312559 gave 485 ns. In the positive-crest replay, 2 of 2 fixed gate-bias endpoints met the modeled gate and receiver limits. Actual gate-supply input power, load removal, held-rail behavior and isolated gate edges still require verification. [Playing faults, gate supply and voltage checks](engineering/whole-amp/simulation/return-swing-review.html#cb404).

**CB-402 and CB-403 · Protection supplies.** The original protection load routing passed 24 of 72 cases. Reducing the U5 feed to 18.2 Ω and using a dedicated U4 heatsink of 1.65 °C/W in both wiring conditions passed 144 of 144 steady supply cases. U4 reached 13.046 V minimum, U5 8.127 V and the hottest junction 96.705 °C. The two floating 18 V sources each have a trial raw-input allowance of 120 mW. Their actual input power and loss-of-bias behavior are open, as are held-rail recharge and fitted cooling. [Supply loads and regulator margins](engineering/whole-amp/simulation/return-swing-review.html#cb403).

**CB-401 · Startup mute.** The original timer polarity accepted a premature rearm in the powered model. Configuring the same LTC6994-1 for falling-edge delay makes its startup output hold RUN clear. All 24 startup cases passed. Both modeled rail-loss sequences required a fresh rearm. The revised adverse-history timing estimate is 2.386 µs. With this timing change and a 50 ns gate command, all four original failures passed the receiver replay, with a 0.154 V maximum. The independent rail-valid signal was imposed. The logic and isolated gate supplies still need actual load and brownout checks. [Logic, test cases and remaining checks](engineering/whole-amp/simulation/return-swing-review.html#cb401).

**CB-399–400 · Effects-return playing level and protection.** All 16 loaded faults were verified. Twelve passed. The four near the positive crest exceeded the 1.00 V playing limit, reaching 1.583 V. At the worst 8 µs fault, a 50 ns gate command kept the residual within 0.154 V at both final time steps. In a separate full-level test, changing the first equalizer capacitor from 82 to 91 pF brought the 20 kHz receiver fundamental from 121.95 to 128.56 V peak. The trial met all three sine targets. The signed clipped waveform differed from the four references by 5.33–6.58%. Verify the startup inhibit and hot supply demand. Measure the fitted gate edges and winding before selecting hardware. [Loaded faults](engineering/whole-amp/simulation/return-swing-review.html#cb399) · [Capacitor trial](engineering/whole-amp/simulation/return-swing-review.html#cb400).

**CB-397–398 · Effects-return protection.** The 90.9 kΩ detector kept all 16 quiet faults within 0.3772 V at JR1. With a preceding opposite-polarity switching pulse it projects a 2.565 µs command. An 82.5 kΩ setting projects 2.385 µs against the 2.500 µs target. Verify the receiver under loaded switching drive and the startup interlock. At 400 kHz, 8/12 µH filter chokes gave 0.175 mV peak of idle carrier at JR1 in the ideal-winding model. [Detector and latch](engineering/whole-amp/simulation/return-swing-review.html#cb397) · [Idle carrier](engineering/whole-amp/simulation/return-swing-review.html#cb398).

**CB-394–396 · Effects-return driver.** The 7.2 Ω trial at 60.23 mA passed 72 of 72 supply conditions. U4 reached 13.134 V and the hottest regulator reached 96.83 °C. At 0.20 W of additional loss, both limiting cases passed, with only 0.031 °C of modeled thermal margin. With independent ±20% choke corners, 16 of 16 quiet-input faults met the 0.700 V limit at both time steps. The largest receiver movement was 0.299 V. Check total current in BD mode and propagation through the detector, latch and shunts. [Supply replay](engineering/whole-amp/simulation/return-swing-review.html#cb395) · [Choke tolerance](engineering/whole-amp/simulation/return-swing-review.html#cb396).

**CB-393 · Transformerless spring reverb.** Reviewed the Carvin tube send against the 600R-1 spring driver using the received tank model. At 1 kHz the two give similar total current. At 5 kHz the tube send gives 5.39 times the total current at the strong input and substantial electrical distortion. All eight existing triodes are occupied. Keep the existing spring send as the prototype baseline. T05 still addresses the separate pedal return. [Results and source drawings](engineering/component-selection/evidence/driver-comparison.html#cb393).

**CB-392 · Bridge pulse timer.** The longest modeled normal drive uses 1.227 µs total differential pulse time at the 376 kHz clock. A 2 µs LTC6994-1 trial leaves 305 ns for external recognition and latching after the ideal threshold crossing. With 100 ns allocated, all four fault pulses stay within 0.255 V at the receiver. Charge the actual protection, timer startup and selected switching mode against the +15 V supply and timing allowances before selecting the circuit. [Timer and waveform calculations](engineering/whole-amp/simulation/return-swing-review.html#cb392).

**CB-390 and CB-391 · Effects-return fault timing.** At zero pedal input, the two receiver shunts kept all four modeled bridge pulses below the 0.700 V movement limit when commanded 2.5 µs after onset. A 2.9 µs command missed in all four. A threshold at the low-voltage winding recognized the 2.5 µs negative pulse at 2.9484 µs, after the failed command time. A working trigger ahead of the output filter and actual driver and winding data are still needed. [Pulse conditions and timing](engineering/whole-amp/simulation/return-swing-review.html#cb390).

**CB-387 through CB-389 · Effects RETURN and speaker research.** The fixed analog filter fits the original clean response and drive bounds in 2 of 24 winding scenarios. The tightest 20 kHz endpoint leaves 20.35 mA for driver idle and unmodeled loss at 90 mΩ per switch. Keep the TI TPA3128D2 as the prototype reference. The domestic HT337B has a mainland supplier and needs hot 15 V data. An earlier clipped output case gave 60.48 W into 8 Ω. First check the Weber Ceramic Chicago 12, 8 Ω / 80 W against the baffle. The Eminence Ragin Cajun 8 Ω / 75 W needs a removable adapter. Its four-frequency free-air model draws 17.4% of reference power at its 84 Hz resonance. T05 is active. [Required inputs, outputs and parts](engineering/component-selection/evidence/driver-comparison.html) · [Filter and driver calculations](engineering/whole-amp/simulation/return-swing-review.html#cb387).

**CB-385 and CB-386 · Effects RETURN.** Neither tested S-1002 feedback law clears both the 20 kHz envelope and loop stability. The lower-resistance Hammond 1608A reaches the upper 20 kHz endpoint in all 24 modeled drive scenarios. Twelve meet all drive bounds. Twelve exceed the power allowance at 20 Hz. The actual 20 Hz exciting current and iron loss decide which result applies. T05 is active. [Feedback check](engineering/whole-amp/simulation/return-swing-review.html#cb385) · [Hammond drive comparison](engineering/whole-amp/simulation/return-swing-review.html#cb386).

**CB-383 and CB-384 · Effects RETURN.** The S-1002 fixed-gain trial reproduces the normal 1 kHz level but strongly boosts 17–25 kHz. Ideal per-harmonic correction can reproduce all 24 clipped traces within the modeled drive budget. The upper steady 20 kHz endpoint exceeds that budget in all six cases, and one fixed equalizer cannot cover the three assumed leakage values. [Waveform and correction bounds](engineering/whole-amp/simulation/return-swing-review.html#cb383).

**CB-381 and CB-382 · Effects RETURN.** At the modeled 2.90 K/W shared heat sink, the 7.2 Ω and 7.5 Ω control feeds clear all 72 loaded supply conditions. The 7.2 Ω option gives 0.144 V of U4 headroom. Carry this bounded supply case into the actual bridge, transformer, dry/wet and overload comparison. Mable lists two domestic windings. Their reverse response and loss still require evidence. [Supply and fault stress](engineering/whole-amp/simulation/return-swing-review.html#cb381) · [Domestic winding limits](engineering/whole-amp/simulation/return-swing-review.html#cb382).

**CB-380 · Effects RETURN.** At the estimated 43.25 mA switching-driver load the existing control regulator input misses 13 V by 0.059 V at low mains. Compare the accepted feed and alternate series resistance against both wiring and cooling limits. [Supply results](engineering/whole-amp/simulation/return-swing-review.html#cb380).

**CB-378 and CB-379 · Effects RETURN.** Two line transformers lack full signal swing. A third winding needs 0.773 A peak at 20 kHz in the ideal load reflection. The tested linear drivers miss the auxiliary-supply headroom or cooling requirement. T05 remains active. [Winding and driver results](engineering/whole-amp/simulation/return-swing-review.html#cb378).

**CB-377 · Effects RETURN.** All five exact transfer circuits put the reference at least 1.023 V below the lower supply at the end of the 8 µs fall. The pins follow it within 1.82 mV. Contact handover had finished. [Refined waveforms](engineering/whole-amp/simulation/return-swing-review.html#cb377).

**CB-376 · Effects RETURN.** Disconnecting both charged branches and terminating the grounded receiver inputs reduced their final excess to about 2 mV. All fourteen cases failed an input limit. The largest grounded lower excursion was 1.027 V. CB-377 measures the reference and the individual pins at that instant. [Switch comparisons](engineering/whole-amp/simulation/return-swing-review.html#cb376).

**CB-375 · Effects RETURN.** All 11 buffered-divider cases stayed quiet and failed the PA input limit. Both 100 ms dual-loss traces ended about 1.08 V above PA+. CB-376 tests disconnection of the input and feedback branches. [Buffered-divider results](engineering/whole-amp/simulation/return-swing-review.html#cb375).

**CB-374 · Effects RETURN.** The capacitors delay the input excursion. A tenfold stronger resistive divider cleared two 8 ms supply-loss cases and failed the zero-span case. Its additional standing current is about 5.40 mA. CB-375 is testing a PNP base-current sink with 11 matched fault cases. [Clamp base-drive comparison](engineering/whole-amp/simulation/return-swing-review.html#cb374).

**CB-373 · Effects RETURN.** 0 of 14 smaller-rail faults passed both the input-pin and receiver-motion screens. The largest input excursion above PA+ was 1.205 V. Keep T05 active. [Rail-loss results](engineering/whole-amp/simulation/return-swing-review.html#cb373).

**CB-372 · Effects RETURN.** Two 680 Ω feed resistors retain a 301.65 V loaded positive rail and leave 6.743 V of negative-supply magnitude at the 350 V absolute limit in the late fault model. The 750 Ω pair misses 300 V in play. The input-clamp trial uses a −4.3 to −5.7 V source. [Four feed choices](engineering/whole-amp/simulation/return-swing-review.html#cb372).

**Output decision · FB-220.** The owner confirmed that S3 stays. Specify 4, 8 and 16 Ω positions and the fixed 4 Ω feedback lead. The combo speaker and the switch are separate parts decisions. [Build requirement](Renegade_Codex_Handoff.md).

**CB-371 · 1 December 2026.** The same low-line input produced 24.30 W at 4 Ω, 25.00 W at 8 Ω, 25.33 W at 16 Ω. All three passed the winding-current checks. At the shared drive, 4 Ω reached 5.24% THD. [Powered selector results](engineering/whole-amp/simulation/output-stage-review.html#cb371).

**CB-370 · 1 December 2026.** The candidate capacitors clear the gain and phase screens at all six hot idle points with nominal component values and at all four capacitor tolerance corners. The largest change from the original circuit at 5 kHz is 0.24 dB. The largest reactive-load voltage peak is 12.13 dB. T04 retains the prototype comparison. [Hot selector and Presence results](engineering/whole-amp/simulation/output-stage-review.html#cb370).

**CB-368 · 1 December 2026.** The 21 kΩ setting met the modeled 25 W, distortion and winding-current requirements at both low mains. Six idle mains cases also completed. The four loaded nominal and high-line inputs also passed. All six mains conditions now meet the modeled clean-power and calibrated winding-current limits. T04 stays active. [Matched output and calibrated winding trip](engineering/whole-amp/simulation/output-stage-review.html#cb368).

**CB-366–367 · 1 December 2026.** At the assumed hot winding resistance, the existing trimmer recovered 25 W in the model at both low mains using 23 kΩ at 108 V and 21 kΩ at 198 V. The speaker model explains a 15.02 dB load-dependent voltage rise at 15.55 kHz. The burst decayed in all six cases. The common bias setting and calibrated winding trip are under joint review. T04 stays active. [Hot output and feedback decay](engineering/whole-amp/simulation/output-stage-review.html#cb366).

**CB-365 · 1 December 2026.** The original circuit passes the matched resistive 8 Ω and 16 Ω cases. One modeled 4 Ω case falls to 9.60 dB gain margin. C22 at 100 pF with 12 pF across R31 clears both margin screens across the 162 nominal cases, with reactive-load voltage peaks still open. Compare it against the original on the prototype. The three boards remain paused. CB-366 is testing the hot-copper 25 W case with the existing bias trimmer. [Three-tap feedback review](engineering/whole-amp/simulation/output-stage-review.html#cb365).

**CB-364 · 1 December 2026.** Keep the 1 kHz / 8 Ω power test and test the installed loudspeaker separately. At 94 Hz and the same 42 mV peak pedal drive, the resistor takes 16.82 W fundamental. The free-air speaker reference takes 3.85 W even as its terminal voltage rises. Next check the output feedback loop across winding models consistent with the Hammond response and cable loads. T04 stays active. [Load, bias and power comparison](engineering/whole-amp/simulation/output-stage-review.html#cb364).

**CB-363 · 1 December 2026.** At the 25 W, 198 V low-line reference, the normalled J4 return needed 41.984 mV peak. Both input channels have the needed gain at full volume. Four detailed PA cases bracket the required 4.157 V peak at JR1. Keep the clean level and overload requirements separate. T04 remains active for the transformer and speaker load. [Signal path and scope](engineering/whole-amp/simulation/return-and-mixer-review.html#cb363).

**CB-362 · 1 December 2026.** The Hammond winding-resistance model met 25 W below 5% THD on both low-mains settings at the drawing resistance. Both exceeded the limit at an assumed 60 °C winding rise (5.068% and 5.179%). The 25 W rating remains open for the hot prototype. Continue the loaded signal-path review with the measured-by-simulation grid-drive requirements. [Output cases and limits](engineering/whole-amp/simulation/output-stage-review.html#cb362).

**CB-361 · 1 December 2026.** The native selector needs all three taps. Mable’s standard 6.6 kΩ option lacks 16 Ω. Hammond 1650HA has all three taps and an LCSC China listing. A simple model using the 1 kHz inductance table misses the published loaded response. Check copper loss and the two loaded EL34 grid drives next. Quantity-one Shanghai cost, polarity, fit and rated testing remain open. [Transformer results in HTML](engineering/whole-amp/simulation/output-stage-review.html#cb361).

**CB-360 · 1 December 2026.** All 48 powered monitor releases reached ready. All three persistent faults blocked ready throughout. The limiting sampled delay was 9.376 µs, with 8.681 µs on the finer replay. Physical cold startup and restart remain prototype checks. The amp review continues with the actual output transformer, speaker connection and feedback tap. [Monitor results in HTML](engineering/whole-amp/simulation/main-supply-review.html#cb360) · [Complete working handoff](plans/renegade-working-prototype/new-chat-handoff.html).

CB-356 · A separate pair of flip-flops held short restart vetoes for at least 502 valid samples. All 2,880 timing trials captured the event. Check the complete cold-start and power-loss sequence against both mains settings. Compare fuse and transformer inrush limits with the evidence for each range. Keep physical measurements on the prototype list. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-355 · The current regulator setting passed all 1,440 steady-state cases. Even with cold tubes and one pass transistor shorted, its lowest current was 5.484 mA. Check short qualification pulses and the receiver reset path before reviewing physical startup and fuse evidence. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-354 · All 12 full-amplifier runs passed at both ends of the new detector load. The 120 V and 220 V nominal runs delivered about 24.99 W. The tightest low-line result was 25.000 W at 4.9421% distortion. Verify cold regulator minimum load and capture short qualification faults between controller samples. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-353 · Restart now requires six checks of the original monitor. A failed 8.192 V shunt blocked permission in both powered fault runs. Check output power and winding current with the two new discharge detectors, then verify minimum regulator load under component faults. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-352 · Two separately wired detectors share the former preload function. When one channel read half voltage, the other blocked an early start. Verify the old monitor’s supply, reference and fault-release state and replay the amplifier with the new preload. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-351 · A separate hardware counter held the four-second restart delay on both mains settings even when both software counts advanced twice per event. The charged-rail detector and actual monitor-ready signals remain to be qualified. Qualify the physical low-voltage and older monitor-ready signals for restart. Verify inlet fuse ratings, calibrated transformer protection and measured output on the prototype. The three boards remain on review hold. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-350 · Both mains positions met the 25 W audio test with transformer current sensing included. At 120 and 220 V the model delivered 24.988 W at 2.091% and 2.111% distortion respectively. All four line-limit cases passed. Check that a restart timing fault cannot shorten the required four seconds on either mains setting. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-349 · Keep the existing current-sense resistor. A calibrated 275 mA trip clears rated playing by 2.604 mA and the calculated overload ceiling by 2.152 mA. These margins depend on the assembled channel meeting its gain and offset targets. Specify the actual preamp low-voltage and monitor-ready signals, check the fault sequence and qualify the inlet fuses and installed protection on the prototype. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-348 · A single low preamp reading can miss charge on the next capacitor. Four continuous seconds at or below 20 V bounded the modeled rebound at 23.204 V, below the 25.565 V reset floor. The monitor must also be ready before a new start request. Resolve the narrow winding-current measurement margin and specify how the restart circuit proves low voltage and readiness. Inlet fuse ratings and the installed startup, heat and clearance checks remain open. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-347 · All six modeled mains points passed the 25 W clean-output test, including 108 and 198 V. At the two nameplate voltages, modeled distortion was 2.085% on 120 V and 2.105% on 220 V. Check that the older raw-powered preamp monitor can reset safely after a brief interruption leaves charge on the early-stage capacitor. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-346 · At 274 mA the model allowed rated output and opened the primary before the winding limit in all tested overloads. The closest playing margin was 0.268 mA. The original 268 mA setting could trip at 25 W. Match speaker power at nominal and high mains and compare those points with the 108 and 198 V results. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-345 · Both independent monitors can stay in the design. At 198 V the limiting selected pair delivered 24.990 W at 4.9225% distortion. The original broader screen-resistor limit also passed at 4.9958%, with very little margin. Test the transformer protection with the centre-tap shunt in circuit and the speaker at matched power. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-344 · Moving one monitor load off the main transformer recovered 6.53 mA of winding current in the limiting 198 V audio test. Both mains settings met the modeled 25 W criterion in that comparison. Test the independent 27 kΩ feed with both actual sensing dividers and calculate the transformer protection margin. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-343 · A lower-current raw feed preserves the independent preamp detector. The calculated current requirement is met from 298.55 V upward. Six powered trip and reset tests passed. Compare the raw and 24 V feed options at full clean power with both transformers set to the intended mains voltage. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-342 · A manufacturer cold start gives 0.434 A²s for the 24 V supply at 230 V. The 3.15 A comparison changes sign when the same pulse shape is scaled to 45 A. Compare lower-loss ways to power the existing independent preamp monitor and repeat the loaded 25 W test. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-341 · The 198 V fine replay misses the 5% distortion limit at 24.99464 W. The four 108 V screen-resistor corners pass. Check the control supply input pulse and reduce the load on the main transformer. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-340 · All 64 startup and fault sequences gave the intended preamp gate state. A maintained rearm request could not reclose the local switch. Verify the loaded 25 W operating points with the independent cutoff connected. Then check physical pass-device switching stress, reference startup and covered heat. All three boards remain on review hold. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-339 · The combined 24 V load is 14.79 W. A 52.8 W control supply keeps the previous margins and supports both mains settings. Check the local preamp guard during startup, brownout and attempted rearm. Keep prototype tests for loaded mains fuses, gate timing, cooling and physical fit. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-338 · The detector and isolated-driver candidates fit the timing allocation. The 550 V calculation assigns 298.82 V to the protected reservoir. Reconcile the new driver with all existing control-supply loads and preserve both mains settings. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-337 · All sixteen shutdown replays stayed below 300 V even with one reservoir capacitor open. The worst was 298.175 V. Check the independent detector, gate driver and high-voltage switch against the opening allowance. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-336 · The 270 repeated-fault simulations reached 332.20 V RMS in the finer run. Keep the original R618 for the prototype. Size the local preamp cutoff for stored charge after a regulator failure. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-335 · The model reached 407.21 V peak across R618 with a 350 V PA step and a disconnected phase-inverter load. Compare repeated rail steps to the actual resistor’s continuous working-voltage and heat ratings. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-334 · The present board routes dry audio to Reverb JR1 through Main JM901. A 478 V clean-stage supply gives a 5.05 V step at the first buffer in the C6-short trial. Test the PA output and wet-buffer edges together at the mixer resistor. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-333 · At 120 V / 60 Hz and 220 V / 50 Hz, stored energy can raise the preamp above its 300 V limit after the primary opens. Trace the C6 short across the two board interfaces. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-332 · The proposed 560 Ω spring output resistor fits the original holes and handles the forced output fault. All 28 loaded shutdown trials passed at 25 ms. An extended 450 V preamp fault reaches a separate mixer resistor’s voltage rating when component values drift. Establish the early preamp rail during startup and regulator failure to settle the R618 voltage rating. Retain prototype checks for actual K3 timing, selector fit, inlet fusing, and covered temperatures. The three boards remain on review hold. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-331 · The 160 V K3 driver candidate clears the voltage and hot-pickup calculations. Its storage-time envelope and actual contact timing remain prototype checks. Resolve the R616 resistor fault with the loaded mixer and retain prototype checks for K3 timing, inlet fusing and covered temperatures. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-330 · All 26 simulated tube faults passed using the calculated relay delays and a two-bounce contact waveform. Check voltage headroom, hot pickup and storage time for the K3 driver. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-329 · Damping both K3 flyback paths brought the slowest contact trial to 24.06 ms. The original driver has 0.4 V upper-voltage margin under the stated assumptions. Apply the new times with contact bounce to the loaded EL34s and compare a higher-voltage driver. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-328 · All 192 U12 trials completed. A stiff downstream 20 kHz fault exceeds the installed R616 power rating. Compare a higher-rated or same-footprint resistor and check the damped K3 coil. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-327 · The original reverb flyback allows up to 34.30 ms in the slow coil trial. The user reverb command can be gated by the tube-trip latch. Qualify the recovery components and damp both coil return paths before integrating the trip. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-326 · The final K3 wet contact recovered the two modeled 1 kHz dry-contact failures at 25 ms. The 50 ms controls exceeded the limit. Check both existing K3 flyback paths and the recovery output load. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-325 · A catalogued CA10 selector implements 120 V and 220 V through both transformers and both fuse ends. The numbered paths pass at either detent. Check K3 spring-mute release and repeat the loaded single-contact faults. Verify the selector recess during prototype assembly. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-324 · The Main return filter changed the result. Either dry contact lost with the mixer mute failed exceeded the cathode limit at 1 kHz. Apply the tube trip to the existing K3 spring-return mute and test both dry faults. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-323 · The modeled optical inputs went dark within 0.690 ms with either cutoff available. Both cutoffs shorted left the receiver lit. Test the loaded tube fault with the actual Main filter and wet signal. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-322 · The three return contacts have a two-path driver proposal, a checked six-pin interface and a source power budget. Time the LED current decay with the cable and stored charge. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-321 · The independent charge check still rejected a half-voltage reading on all 216 stage requests after the startup shunt allowance increased to ±3%. All 32 normal cases retained both permissions at the tested readout allowance. Carry the tube trip into the return-contact drivers. Check physical switch and fuse coordination, full inlet surge, regulator behavior and hot mounting. Prototype current-pulse and thermal measurements follow assembly. The three boards are on review hold. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-320 · The two intended selector positions give the Hammond and Triad their correct primary connections and select the corresponding fuse. Both low-line settings delivered 25 W within the stated tolerance. Final switch hardware and fuse coordination remain open. Check the shared startup shunt over its full part limits and carry the tube trip into the return-contact drivers. Verify the selected mains hardware and inlet surge before wiring. Complete the regulator and heat checks. The three boards are on review hold. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-319 · At 25 W the highest indicated winding current stayed 12.48 mA below the trip. When the actual modeled winding reached its rating, the lowest indicated current was 8.66 mA above the trip. Both healthy note sequences played through. Connect the tube trip to the return-contact drivers and check the existing startup sensor with the shared shunt at its part limits. Complete the inlet surge, regulator behavior and hot mounting checks. Prototype measurements follow assembly. The three boards are on review hold. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-318 · At both low mains voltages, the four independent screen-feed limits met the 25 W test within 0.025 W. The highest distortion was 4.745% and the hottest screen grid dissipated 4.069 W. Check the current-sensing margin on the Hammond winding. Carry the tube trip into the existing return-contact controls. Complete inlet startup current, resistor mounting, light-load screen regulation and PA cooling. Bench checks follow assembly. The three boards are on review hold. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-310 through CB-317 · A healthy 200 ms note could trip the old cathode detector. A 16.5 kΩ divider clears that note and six repeated notes at both mains settings. Sending the trip to the existing return contacts limited the hottest 100 ms tube current to 146.42 mA with the mixer mute failed in 14 trials. The inlet fuse now has separate 120 V and 220 V startup comparisons. The main and effects-return banks set a 19.38 J hot dump-resistor trial. Carry the tube trip into the existing return-contact controls. Check the winding-sensor margin, complete inlet startup current, hot resistor mounting, light-load screen regulation and PA cooling. Bench checks follow assembly. The three boards are on review hold. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-305 through CB-309 · With guard and regulator loads included, 2.2 kΩ screen feeds gave 5.065% distortion at 25 W on 198 V mains. The 1.8 kΩ trial delivered 24.993 W at 4.546% on 108 V and 24.999 W at 4.642% on 198 V. The two shunt-reference models agree on DC handover near 378 V. At light load the transient model shows a 15.31 V swing. A 505 V fault gives a 426.26 V screen bound at the assumed response time. Over the trip and subsequent discharge, the hotter dump half absorbed up to 11.79 J. Carry the 1.8 kΩ feeds into the winding and tube trip-time checks. Check the actual resistor pulse and mounting ratings, PA-bank reverse feed, light-load regulation and primary fuse coordination at both selector settings. Keep contact and SCR timing, cathode protection, PA340 cooling, fit and hum on their evidence lists. Placement and routing remain on hold. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-293 through CB-304 · Startup interlock trials blocked held requests and pre-existing single welds. Four loaded low-line runs met the 25 W comparison below 5% distortion with 3 or 6 V of screen dropout. An independent screen dump held its 500 V fault calculation below 450 V at the proposed timing. The revised screen regulator met the feedback target at 432 component corners and 204 additional operating points. These are separate tests. Combine regulator and guard loads with the tube amplifier, recheck 25 W and overload, and test the transition between dropout and regulation. Confirm contactor and SCR timing, inlet/fuse coordination, regulated-rail faults, cathode limits, PA340 timing, cooling and physical fit before resuming layout. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-290 through CB-292 · Two series contactors interrupted the cabinet-floor 372JX with either contactor welded in all eight modeled conditions. Both welded defeated interruption in all eight. The 24 V coil supply has 0.87 W of calculated reserve. The refined transformer surge peaks were 42.78 A and 27.81 A at the two selector settings. Prove startup and restart inhibition using the two mirror contacts. Verify the coil clamp, actual interruption time, inlet surge and fuse coordination. Retain the three-board hold. Screen regulation, cathode limiting, PA340 timing and cooling remain open. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-284 through CB-289 · Main-only power loss now clears both bypass permissions in the model. After a 20 ms interruption, eight healthy restarts completed both steps. All failed-mute and half-voltage cases blocked the first step. A second rectified heater pickup reduced the worst stuck-detector phase result from 492.70 to 70.15 mA. The remaining calculated opening margin is 0.585 ms. Check the actual independent primary disconnect against the combined inrush, loaded interruption, release time, coil budget and a welded contact. Retain the three-board review hold. Confirm installed detector timing, coil motion, floor harness, cabinet fit and hum at the prototype. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-279 through CB-283 · A dedicated RS-15-12 relay feed set to 12.45 V leaves 0.447 V of calculated hot pickup reserve. The faster clamp gives a conditional 19.67 ms release estimate. The physical opening time remains unverified. With both bypass contacts held, four 20 ms outages exceeded the early winding trip and missed the late one. Four 50 ms playing-load cases tripped late. Carry a separate missing-cycle latch into the next circuit check. The main transformer stays on the cabinet floor. [Complete HTML review](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-274 through CB-278 · The Hammond 372JX stays on the cabinet floor. An independent winding-current measurement blocked both bypass commands in all 108 simulated half-voltage cases. All 32 healthy starts passed with working sensors. Adding the three coils to U4 pulled its bus as low as 6.67 V. A separate IRM-10-12 has 1.01 W of calculated margin. The bypass relay still falls short by 0.16 V in the 85 °C pickup estimate. Check stale or missed cycles, control-power loss, actual contact release and hot pickup. Check welded-contact containment and the floor harness before board layout. Cabinet fit and loaded hum belong to the prototype. [Full main-supply review in HTML](engineering/whole-amp/simulation/main-supply-review.html) · [PDF for printing](engineering/whole-amp/simulation/main-supply-review.pdf)

CB-271 through CB-273 · The cabinet-floor trial places the upright Hammond 372JX on the rear-view left and the flat spring tank front to back on the right. The reference speaker clears the transformer body by 14.65 mm and the trial tank cable space by 21.25 mm. The tank lane needs 159.5 mm of usable floor depth, still unverified. Keep the output transformer near the power tubes. [Floor plan and 3D model](engineering/whole-amp/simulation/main-supply-review.html#cb273)

The new isolated startup detector rejects a broken upper sense lead when both voltage windows are enforced. The voltage-only design admitted all 16 failed-mute starts with a half-gain fault. CB-274 and CB-275 add the independent current check. [Detector fault results](engineering/whole-amp/simulation/main-supply-review.html#cb271)

CB-263 through CB-270 · With the startup diode fitted, the six-tube model delivered 24.9996 W at 4.631% distortion on 108 V and 24.9983 W at 4.712% on 198 V. Both met the 25 W target into 8 Ω. A timed bypass alone tripped winding protection on all 16 warm restarts. Checking the voltage across the precharge resistor before closing each contact allowed all 32 healthy simulated starts and blocked all 16 failed-mute load cases before the first closure. The voltage detector is still modeled. [Rated output](engineering/whole-amp/simulation/main-supply-review.html#cb263) · [Startup and failed-mute checks](engineering/whole-amp/simulation/main-supply-review.html#cb270)

CB-248 through CB-262 · The modeled tube trip and mixer mute limited cathode fault current. Winding protection distinguished playing bursts from sustained overload. A diode limited cold screen-capacitor overshoot. [Tube protection](engineering/whole-amp/simulation/output-bias-review.html#cb253) · [Winding protection](engineering/whole-amp/simulation/main-supply-review.html#cb256) · [Screen protection](engineering/whole-amp/simulation/main-supply-review.html#cb261)

CB-223 through CB-247 · With the six tubes, split heater feed and output protection on the same transformer model, the amplifier delivered 25.011 W at 4.625% distortion on 108 V and 25.003 W at 4.688% on 198 V. Precharging the heater reservoirs cut the modeled charging peak from 83.46 A to 8.98 A. The main high-voltage winding still reached 379.57 mA RMS in sustained overload against 288 mA rated. A short across tube B’s cathode limiter allowed 166.71 mA. [25 W match and faults](engineering/whole-amp/simulation/output-bias-review.html#cb233) · [Combined 25 W and heater tests](engineering/whole-amp/simulation/main-supply-review.html#cb246)

CB-221 and CB-222 · A 375 V trial screen supply and 25 kΩ bias trim gave 24.976 W at 4.502% distortion at low line. In high-line overload the hotter screen reached 7.740 W, but tube A averaged 187.88 mA from plate and screen against the 150 mA cathode limit. The model also cut both tubes off at idle. [Screen supply and bias trials](engineering/whole-amp/simulation/output-bias-review.html#cb222)

CB-213 through CB-220 · The 5 kHz clean overload reached −147.43 V at the return. A 680 kΩ bleed held the modeled quiet mute step to 0.661 V with the latest detector timing tested from the divider corners. At 2 µs the step exceeded 0.700 V. A grounded clamp trial put an input below ground. The fixed feed required for a 10 ms split-supply cutoff pulled the simulated low-line rail down to 246.32 V. [Effects-return and PA protection review](engineering/whole-amp/simulation/return-swing-review.html)

CB-212 · At 1 kHz and 24.62 W dry output, 4.65 mV peak from the simulated spring pickup added 1% wet voltage at the mixer. At 46.50 mV it added 10%. Actual tank output remains a prototype check. [Spring pickup and mixer levels](engineering/whole-amp/simulation/return-and-mixer-review.html#cb212)

CB-207 through CB-211 · Power and Control now has a 17-sheet drawing covering all 269 electrical pads. Four relay-interface ERC findings and two missing PCB symbol links remain. Individual relay anode shunts suppressed the simulated 100 µs command short. A short simultaneous with rail loss still produced a pulse. The upright 372JX exceeds the closed upper tray by at least 33.22 mm. All three PCB layouts remain paused for the course review. [17-sheet schematic](engineering/whole-amp/three-board-layout/review/Renegade-PowerControl-schematics.html) · [Relay fault tests](engineering/whole-amp/simulation/relay-interface-review.html) · [Transformer fit and heater voltage](engineering/whole-amp/simulation/main-supply-review.html#cb211)

CB-206 · Restored 29 references on five editable Power and Control sheets. Native checks match 110 of 129 footprints, 245 pins and 65 nets. Four existing relay-interface ERC findings remain. [Read the supply schematic](engineering/whole-amp/three-board-layout/review/Renegade-PowerControl-schematics.html#sheet-10).

CB-203 through CB-205 · At low line, 1 kΩ brought modeled distortion at 25 W down to 3.61%. At high line it put 459 V on the idle screen and drove screen dissipation to 17.76 W. Retain the 4.7 kΩ reference for review. At nominal 25 W, the transformer centre-tap pulse reached 0.960 A peak. CB-205 identified the missing supply drawing restored at CB-206. [Review and return-path drawing](engineering/whole-amp/simulation/output-bias-review.html).

CB-202 · At the 5% distortion comparison, the 372JX model delivered 19.87 W at 108 V and 19.79 W at 198 V. Both nominal mains cases reached 25 W below 5%. [Line sensitivity and operating limits](engineering/whole-amp/simulation/main-supply-review.html#cb202).

CB-198 through CB-201 · At 25 W on 120 V and 220 V, the 372FX reference gave 5.92% and 6.00% modeled distortion. The larger 372JX gave 4.74% and 4.76% with the same bias trimmer setting. Keep PCB work on hold. [Main supply and transformer evidence](engineering/whole-amp/simulation/main-supply-review.html).

CB-197 · The native normal loop now runs end to end in the loaded model. About 42–44 mV at J4 drives the 6.6 kΩ case into the 25 W region. [Complete channel and mixer review](engineering/whole-amp/simulation/return-and-mixer-review.html#cb197).

CB-196 · The wet injection branch accounts for most of the 0.84 dB dry loading at 1 kHz. Both mute states preserve the dry path. [Matched-power tests](engineering/whole-amp/simulation/return-and-mixer-review.html#cb196).

CB-195 · The course review found 4.94% modeled THD near 25 W at 6.6 kΩ and 6.20% at 7.6 kΩ. Strong-burst grid recovery took 47 ms. Transformer selection, clean rating and PCB work remain open. [Output-stage review](engineering/whole-amp/simulation/output-stage-review.html).

CB-194 · The relay clamp suppressed reverse voltage in the electrical fixture. A 1 ms fault still requires contact testing. [Clamp evidence](engineering/whole-amp/three-board-layout/layout.html#cb194).

CB-193 · A crossed relay input can exceed 5 V. A protection diode at each physical LED is under review. [Fault study](engineering/whole-amp/three-board-layout/layout.html#cb193).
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

CB-122 · Both enabled relay drivers need 330 Ω feeds to keep the LM317L within its 5 V reference test condition at low line. Use the revised stimulus files for the contact fixture. Physical contact and covered-temperature checks remain open. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb122).

CB-121 · Use each AQV209G contact directly in the isolated 9 V loop; an open MAIN hides a BYPASS pulse in the assembled circuit. Sixteen simulated LED pulse shapes are ready for comparison with the delivered stimulus. Physical contacts remain unmeasured. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb121).

CB-120 · Keep the audio network and PA fit pattern. Select the passive 10 kΩ relay-input bleed for the isolated contact test. The 3 ms late-short pulse is gone; at 1 ms the real contact response is unknown. A 7.4 Ω U4 feed meets the modeled voltage and thermal targets. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb120).

CB-119 · A separate return switch fixes the cold-start pulse in simulation, but a welded switch subjects its gate to −24.07 V against a ±12 V rating. Keep layout on hold. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb119).

CB-118 · A base clamp blocks 32 late commands in simulation. A forced-high command during startup still produces 7.685 mA. The revised 19.1 Ω feed restores U5 headroom. Covered cooling and contact timing remain open. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb118).

CB-117 · Opening the raw relay feed stops sustained current, but a false command 3 ms after logic collapse still draws an 11.4 mA pulse from the input capacitors. Inhibit the low-side drivers directly. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb117).

CB-116 · The held-rail supervisor clears the modeled permits on sustained sag and power cycling. TI model timing at 70 °C contradicts its reference-load specification. Covered fit, hot reset and driver inhibition during logic power loss need hardware evidence. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb116).

CB-115 · The revised cooling fixture targets 96.77 °C at U4 and 96.82 °C at U7 at 70 °C inlet. Both sink performance and tab joints require measurement with the cover installed. Cabinet fit and cutoff bench timing remain open. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb115).

CB-114 · Either working fault input holds both PA permits off after a 12 V short clears in simulation. Gate readiness at the flip-flop data input. A gated ARM clock restarts with the button held. Hot contacts, mixer response and power-on reset still need fixture evidence. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb114).

CB-113 · The extra veto load passes 36 source cases and 72 regulator checks. U4 retains 86 mV of input margin and reaches 98.78 °C in the covered-sink model. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb113).

CB-112 · A 12 V loss now has a separate cutoff-LED power switch candidate. With 100 nF at each driver the modeled LED current falls below 10 µA within 0.925 ms of the rail threshold. Recovery still needs a cleared RUN latch. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb112).

CB-111 · The 12 V regulator can exceed 132 °C under a sustained high-line short. A raw-powered latched temperature monitor is a fixture candidate. Forced shutdown passes 36 controls. The actual hotspot, latch and PA mute response remain open. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb111).

CB-110 · U4 pin 1 now has a 1.80 kΩ candidate current limit. All 48 short transients finished. The loaded high-line short still dissipates 9.61 W and requires a sustained-fault check. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb110).

CB-109 · The SK 624 75 and SK 426 75 auxiliary pair clears the proposed 130 mm tray in the drawing, with 4.928 mm left at U4 before clamps, leads and tolerances. The earlier rear-board volume conflicts. Covered cooling, cabinet fit and actual cutoff timing remain open. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb109).

CB-108 · U4 reaches 107.925 °C when 70 °C air coincides with the restricted shared sink. A dedicated U4 sink and a separate U5/U6/U7 sink reach 98.833 and 98.545 °C at their hottest devices under the new installed targets. Both bare sinks cannot share the proposed end wall. Covered thermal measurements, cabinet fit and cutoff timing remain open. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb108).

CB-107 · With pass and guard failed through, opening the precharge bypass leaves 29.612 mA at 10 ms if the main disconnect is welded. At 550 V the unloaded PA crosses 350 V at 74.087 ms. The 9 V fixture distinguishes main isolation from precharge conduction before the hot cutoff test. Cabinet fit and covered heat also remain open. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb107).

CB-106 · A welded feed with early source loss duplicates a genuine 2.001 ms opening. After source recovery the welded path reaches 353.190 V. The revised scope reader requires a sustained drive and settled current for a timing pass. Cabinet fit, covered heat and bench cutoff evidence remain open. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb106).

CB-105 · Two 470 Ω feed resistors and the revised raw filter hold the worst modeled PA peak to 348.926 V. A 5 ms residual-current tail still misses the 10 ms interruption deadline after 8 or 10 ms at full feed. The scope reader distinguishes both failures. Cabinet fit, covered heat and real cutoff waveforms remain open before layout. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb105).

CB-097 · With an added 8 mA monitor load, 7.5 Ω restores U4 input to at least 13.106 V and holds modeled junction temperature below 97.97 °C. Two independent references veto 550 V after a single reference fault. With 100 µA backfeed and one bleed open, rearm takes up to 46.55 s. Covered cooling, interrupted-current timing and the Fischer cabinet fit still need physical evidence. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb097).

CB-092 · The 6.8 kΩ precharger reaches 300 V within 3.904 s with the modeled sensing load. The filtered bypass witness rejects all 48 fixed-position rail steps. The loaded PA rail stays at 309.00–310.59 V. The raw window vetoes 550 V in all eight tested single-resistor fault classes. Divider stress, a shared reference fault, physical interruption, covered cooling and cabinet fit remain open. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb092).

CB-082 · The independent PA cutoff candidate now limits the modeled 550 V guard-bypass fault with 10 ms delay to 349.247 V. Startup reaches 300 V in 3.936 s. The four-film reservoir doubles stored energy. Physical timing, pin overshoot, pulse stress, cooling and cabinet fit remain open. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb082).

CB-079 · Finite PLAY banks pass 24 loaded tone cases. All 128 feedback-capacitance cases meet the gain limit. Cabinet fit, measured bias impedance, mute timing and covered heat remain open before three-board layout. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb079).

CB-077 · The 38.200 kΩ setting passes 7,004 gain sweeps and 96 loaded tones. Added damping passes 64 quiet shorts and 128 regulator faults. The exact bulk resistor passes a bounded single-pulse comparison. Physical cabinet fit, covered heat and actual bias impedance remain open. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb077).

CB-063 · The alternative 400 V windings narrow the simulated gain span. The 3.9/8.2 mH pair misses the quiet-mute limit by 1.331 mV. The 120 pF trial, PA cooling and rear-cover fit remain under test. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb063).

CB-050 · The revised filter passes 30 loaded signal and mute cases. Giving U5 its own sink lowers the worst modeled U4 junction to 97.49 °C. Independent component spreads, assembled temperatures and rear-cover fit remain open. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb050).

CB-042 · Four reservoir cans pass the imposed cold supply cases with only 4.4 mV negative margin. All 32 finite-bank faults pass. Four quiet pulses exceed 0.70 V and three 20 kHz cases exceed 1% distortion. Changing the bridge bias resistors does not clear the limit. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb042).

CB-038 · The integrated LT1763/SiC model finishes all 32 regulator fault cases below 1 V at the mixer. Cold auxiliary troughs, the regulated charger, real isolation and covered fit remain open. [Results and remaining checks](engineering/whole-amp/effects-loop/common-buffer/charger-protection.html#cb037).

CB-031 · The raised READY threshold leaves 19.6 mV in the cold finite-bank simulation. The empty bank reaches READY within 69 ms at the modeled charge limits. Actual charger isolation, recovery, cold rail voltage and cabinet fit remain open. [Model limits and hardware checks](engineering/whole-amp/effects-loop/common-buffer/shunt-device.html#cb030).

CB-029 · Charged-reserve and fault tests finish 93/93. Cold margin is 0.432 mV. Charger short heating and cold auxiliary rail troughs remain open. [Charged-reserve and transformer results](engineering/whole-amp/effects-loop/common-buffer/shunt-device.html#cb028).

CB-026 · The 4.7 MΩ / 560 pF mute passes the five-case audio and post-note screen. The 50 VA transformer passes the bounded split-charger supply matrix. A hot bridge can exceed its charge-current allocation. Three-board layout remains on hold. [Return and charger checks](engineering/whole-amp/effects-loop/common-buffer/shunt-device.html#cb025).

CB-020 · Two independently powered mute bridges survive either pre-existing bias short in the completed 2 V cases. A short across a charged bank still exceeds the quiet limit. [Charged-short tests](engineering/whole-amp/effects-loop/common-buffer/shunt-device.html#cb020).

CB-019 · The bridge capacitor bank carries the modeled 3.01 ms charger loss. With 2.0 V initial charge, one bulk capacitor and eight local bypasses, the four crest faults stay below 0.680 V in the 1 ns runs. A short across the local bias still defeats the bridge. Qualify the independent fault path, charging and physical assembly before layout. [Reserve test](engineering/whole-amp/effects-loop/common-buffer/shunt-device.html#cb019).

CB-018 · A biased four-diode bridge passes 14 loaded audio checks and 10 post-note checks in simulation. With held bias of at least 1.5 V in the tested cases the playing residual peaks at 0.831 V. A shorted bias supply reaches 2.318 V. Qualify the hold-up supply, real diodes, cutoff and cabinet before three-board placement. [Bridge and failure records](engineering/whole-amp/effects-loop/common-buffer/shunt-device.html#cb018).

CB-015 · Three-board return placement stays open. The revised network passes 512 gain corners. A one-way shunt bias passes all 12 signal-level tests but produces a 2.225 V mute pulse against the 0.70 V limit. Check the low-voltage receiver fixture, floating driver and the full-size rear-cover kit. [Circuit and fit evidence](engineering/whole-amp/effects-loop/common-buffer/shunt-device.html).

CB-013 · The normally-on SiC return mute passes the 32 nominal-device gain corners and the 20 signed current pulses. A device mismatch produces 3.926 V against the 0.70 V switching limit. Bias supply, installed devices, cooling and rear-cover fit remain open. [Shunt and fault results](engineering/whole-amp/effects-loop/common-buffer/shunt-device.html).

CB-011 · Hold three-board return placement. Full-level hot gain is −0.453 dB. One remaining local film capacitor and a 10 ms delayed guarded cutoff hold the modeled PA rail to 346.51 V. U4 is 88.15 °C at 60 °C air. The charge-dependent low-level response, actual switching and covered-cabinet fit remain open. [Gain, cutoff, cooling and illustrated full-size cabinet guide](engineering/whole-amp/effects-loop/common-buffer/gain-cutoff-template.html).

CB-009 · Hold return placement. The revised PA rail holds the low-line load in simulation. The 400 V winding pair, hot regulator margin and recessed Fischer mount require an assembled check. Approximate cover-on depth is 155 mm. [Winding, supply and fit report](engineering/whole-amp/effects-loop/common-buffer/winding-rail-fit.html).

CB-008 · Hold return placement. The fast shunt contained the specified sudden silent fault in simulation. A 50 VA Triad winding carried the modeled load with revised regulators. The flat-base Fischer sink clears only the shallow-tray depth screen. Qualify gate timing, winding pulse voltage, audio corners and installed cooling. [Sudden-loss and fit report](engineering/whole-amp/effects-loop/common-buffer/sudden-loss.html).

CB-007 · Hold return-stage placement. With one reservoir open, the modeled 2 ms cutoff holds a 440 V pass short to 344.51 V. Sudden rail loss reaches the mixer before mute, 48 of 72 optical-mute cases exceed winding current, and the internal mount can trip during full output. An external-wall cooler is the next thermal candidate. [Supply, parts and fault report](engineering/whole-amp/effects-loop/common-buffer/supply-cutoff.html).

CB-006 · The PA340CC and OPA134PA models drove the CB-005 overload target at 135.54 V peak and 0.292% THD. A sagged supply failed at 1.367% THD. Qualify the protected supply, startup mute, serviceable carrier and heat path before placement. [Engineering record](engineering/whole-amp/effects-loop/common-buffer/apex-return.html).

November 27 · CB-005. The composite effects return now has a nine-case simulation against the modeled spring-send, mixer and phase-inverter load. At 20 kHz, 100 pF of added wiring capacitance brings the external current estimate to 1.948 mA at the 135 V peak overload target. Keep the 2 mA servo out of the board layout. Carry the measured harness capacitance, exact device models, hot operating limits and protection into the next recovery design. [Engineering evidence](engineering/whole-amp/effects-loop/common-buffer/composite-review.html#integrated-load).

November 26 HD-005:680ohm feed candidate screened over570–805ohm;36DC and4audio runs complete,374 evidence checks pass. Minimum behavioral headroom margin1.082V; real pass circuit and independent fault disconnection remain open. Exact Vishay PR03 candidate has a ten-piece RS China route with stock shipping from elsewhere; Shanghai checkout unverified. No native adoption or populated-fit release. [HTML evidence](engineering/component-selection/heater-divider-rating/ceiling-review.html).

November 26 HD-004: coupled preamp supply screening completes16 DC and six audio cases;197 evidence checks pass. Passive cold rail exceeds300V; proposed3.3k regulator feed causes low-input dropout. The shared-screen audio confound was corrected and retained as rejected evidence. Real ceiling/protection, native adoption and populated fit remain open. [HTML evidence](engineering/component-selection/heater-divider-rating/supply-review.html).

November 26 HD-003: 16 reference transients and five paired audio runs complete; 171 arithmetic/source/preservation checks pass. The proposed 39k/39k split heater reference has a conditional 9.024V voltage margin and includes the full cold cathode return. The 100k trial was rejected. About25W and sampled treble are retained in the generic model; actual300V ceiling, faults and isolated windings remain unresolved. Native CAD unchanged; no fit or fabrication release. [HTML evidence](engineering/component-selection/heater-divider-rating/correction-review.html).


November25 relay-latency checkpoint (VAL-048): native R341 is1k in source/schematic/PCB; the inhibit candidate requires an unadopted4.7k change, now guarded explicitly.48 coil-current cases and refined turn-off simulations show that driver-off cannot be treated as immediate contact muting. Re-enable solver failures remain recorded; full fault/audio response is unqualified. Native blocks, sockets, PCB and chassis are unchanged. Chinese purchasing/Shanghai delivery and populated fit/tool access remain open. [Evidence](brain/records/VAL-048-relay-latency-boundary.md).

November25 rail-delay checkpoint (VAL-047):192 conditional corners and384 independent current-integration comparisons support the timing calculation. Ten arithmetic/logic screens pass; a separate brief-fault hold screen fails. Sustained-fault recovery54.650–864.386ms does not guarantee a full delay after0.1–1ms faults or quiet relay switching. Exact hot limits/full-circuit timing and precision-resistor sourcing remain open; proposed33k part has zero domestic stock. KNSCHA timing capacitor has stock356/minimum1, with Shanghai checkout unverified. No native change, socket exception or fabrication release. [Evidence and next action](brain/records/VAL-047-rail-inhibit-delay.md).

November 24 transformer-option checkpoint (VAL-034): 72 cases and eight refinements compare documented 115/230V candidates in requested 120/220V modes. The only zero-flag typical-value combination retains just21.2mV negative-rail margin; no part adopted. Prepared a Chinese supplier inquiry for output/main/auxiliary winding data, dimensions and Shanghai pricing/order routes; not sent. Native circuits, functional blocks and fit gates unchanged. [Record](brain/records/VAL-034-transformer-options-inquiry.md).

November 24 supply-current checkpoint (VAL-033): corrected the auxiliary model to use the existing cold-coil screen, retaining R215. Seventy-two cases and four refinements complete; independent current accounting and eight negative controls pass. Forty-four cases still flag input-range/winding limits; maximum conditional winding RMS 0.2941 A and regulator heat 4.258 W. Rectifier/capacitor pulse metrics and the 4.3815 A nominal-plus-pilot heater inventory are recorded; complete current/copper, China procurement, populated fit and full drill access remain unqualified. Native CAD and functional blocks unchanged. [Record](brain/records/VAL-033-supply-cold-loads.md).

November 24 branch/divider checkpoint (VAL-032): seven additional Reverb square T-junctions replaced by 14 tangent arcs; 21 segments shortened, widths/pads/nets/drills preserved. Fresh Reverb DRC has zero violations and zero open connections; chained socket checks pass. Four other-board branch candidates and all-path current qualification remain open. Divider stability improves shorter endurance margins, but extended screens and exact Chinese stock remain unresolved; no supervisor replacement adopted. Mechanical receipts refreshed; populated chassis and full drill access remain pending. [Record](brain/records/VAL-032-reverb-branches-divider-stability.md).


November24 U12 routing follow-up (VAL-031): reported square T replaced by two tangent arcs; eight nearby chamfers enlarged.23 segments changed, two arcs added; pads/nets/widths/drills preserved. Fresh Reverb DRC0/0 and combined socket checks pass. Copper inventory covers134 board/net entries;11 other branch candidates and per-path current qualification remain open. Mechanical receipts refreshed; chassis fit and full drill access are not cleared. [Review](engineering/whole-amp/pcb-measured-r/review/u12-routing-review.md).

November24 socket/brownout checkpoint (VAL-030): five DIP footprints corrected (52 holes to1.0mm); C352 moves0.3mm to clear the larger socket. Native checks show no new ERC/DRC findings.36 bounded reset/brownout runs complete; threshold/noise, clock release, actual rail collapse and supervisor carrier remain open. Socket CAD roundtrips pass but support-plane fit still fails. Received chuck diameter46mm is recorded; full drill body/bit access remains pending. U12 square T and all-path current budgets remain routing work. No fabrication release. [Record](brain/records/VAL-030-sockets-brownout-tool-measurement.md).

November 24 reset/socket checkpoint (VAL-029): existing U1C/D now condition reset edges; six intended pin changes and 27 tracks/one via verified with no new ERC/DRC findings. Control79 unconnected/13 existing DRC. TPS3890 manual-reset discrepancy traced to the unmodified model; supervisor threshold/carrier and actual brownout remain open. Domestic TE DIP socket candidates verified; five native socket footprints need 1.0 mm holes and larger courtyards. Provisional 10.38 mm socket-plus-chip height now enters a separate mechanical screen. Sockets retained; no exception. Populated three-board chassis and actual drill access remain unqualified, drill dimensions deferred November25. [Review](engineering/whole-amp/control-switching/edge-review.md). No fabrication release.

November 24 control-switching checkpoint (VAL-028): KiCad execution recovered. AO3400A Q1/Q2 and local D333/D342 clamps integrated; native pin/geometry/drill preservation checks pass. 55 bounded simulation runs retained, with local-clamp/decoupled peaks below13.47V and explicit failing controls. Control84unconnected/13existingDRC findings. TPS3890 reset candidate remains unadopted; sockets and populated three-board fit remain open. FB-117 allows documented performance-based IC socket exceptions; none adopted. No fabrication release. [Review](engineering/whole-amp/control-switching/review.md).

November 24 preload checkpoint (VAL-027): R215820Ω is now integrated in source, native supply schematic and Control PCB with exact-family UNI-ROYAL footprint. Both0.9mm round PTH hits and unchanged prior components/nets/geometry verified.72updated supply cases plus2refinements complete; minimum-load flag removed,41cases retain input-range/winding flags (max0.2851A, conditional4.167W). No new ERC/DRC violation; existing routing and socket/fit holds remain. Current domestic stock/Shanghai delivery unverified after search login redirect. Existing G50 reset-release failure confirmed, not fixed. Next: socket-compatible supervisor/relay chain, actual auxiliary magnetics and regulator contacts/heatsink; actual drill deferredNovember25. [Review](engineering/whole-amp/aux-supply/preload-review.md).

November 24 auxiliary-supply checkpoint: [VAL-026](brain/records/VAL-026-auxiliary-supply-envelope.md) adds72 raw-supply cases,4 refinement runs and3 proposed-preload comparisons. Evidence checks pass;48 baseline cases have overlapping minimum-load/input-range/winding-current flags. Maximum conditional regulator heat4.04W; assumed half-winding current reaches0.279A against provisional0.25A.820Ω5V preload is tested as a proposal only. Actual sockets, transformer and heatsink remain unqualified; source/native CAD unchanged. Continue exact parts, startup/reset and populated three-board fit; drill envelope pendingNovember25. No fabrication release.

November 24 exact-capacitor checkpoint: [VAL-025](brain/records/VAL-025-panasonic-package-checkpoint.md) integrates seven Panasonic packages across source, native sheets and Control/Reverb boards. Four incorrect lead pitches are corrected; all14 selected round PTH hits match native Excellon.28 preservation checks and18 package checks pass. Six C212 NEG_RAW segments repair the new clearance conflict with H/V/45-degree routing. Strict DRC remains234unconnected/68missing wire courtyards; Reverb0/0. All16 IC/tube socket requirements remain tracked but their assemblies are not qualified. Exact sockets, local bypass/thermal checks, real transformer/RETURN behavior and populated three-board fit remain next; drill envelope pendingNovember25. No fabrication release.

November 24 socket/bypass checkpoint: [VAL-024](brain/records/VAL-024-socket-bypass-checkpoint.md) records all ten ICs and six tubes under the socket requirement. Six inventory checks and three negative controls pass; actual socket assemblies remain unqualified. C212 corrected from2.2µF to47µF aluminium in circuit/schematic/Control PCB value, with current Chinese stock evidence for EEUFR1H470. Eleven preservation/value checks pass; ERC and non-airwire DRC findings unchanged. C212’s2.5mm part pitch still conflicts with the provisional3.5mm footprint, and U7’s direct-lead drill fails a maximum-rectangle fit screen. Next: exact socket/contact and capacitor footprints, local regulator bypass/thermal qualification, and parts-driven populated fit. No manufacturing release; drill envelope still deferred to November25.

November 24 loaded-winding/capacitor checkpoint: [VAL-023](brain/records/VAL-023-loaded-feedback-capacitor-fit.md) records 87 loaded-tap AC cases, four HF bursts and 312 passing evidence checks; 42 cases fail the engineering response screen and no compensation is adopted. Corrected P057 mixed part metadata: all four native power-capacitor footprints have incompatible row pitch for CRC FC6136; two centered maximum-body pairs overlap by 0.95 mm. Native circuit/boards remain unchanged. Exact magnetics and capacitor footprint/placement resolution are next; fabrication and populated fit remain held, drill envelope pending November 25.

November 24 transformer/feedback checkpoint (FB-112): separated magnetic parameters and completed83 AC cases,18 independent terminal checks,five0.5s diagnostics and four HF ring-down controls.283 evidence checks pass. A coarse timestep hid oscillation in a rejected compensation candidate; fine/refined runs expose it. No compensation/native PCB change adopted; exact transformer qualification remains open. FreeCAD current-board/16-hole native+STEP diagnostic verified; trial flange budgets exceed provisional cabinet by41mm width/20mm depth,196 footprints lack3D models. Blocks preserved; routing/populated fit and fabrication remain held. Drill envelope deferred until November25. FB-113 adds treble retention for occasional acoustic use;48 matched5/10/20kHz comparisons retained. [Diagnosis](engineering/whole-amp/effects-loop/feedback-review.md), [CAD fit study](engineering/whole-amp/mechanical/review/board-fit-review.md).

November 24 output-protection checkpoint (FB-111): R41/R42 changed from1k/5W to4.7k/minimum10W in the circuit and native schematic. Ten coupled-transformer acceptance transients complete;104 evidence checks pass; refined output24.536W near5% modeled THD. Maximum checked screen/resistor averages5.232W/5.512W at explicit assumed corners. Native nets, other fields and PCB geometry preserved. Added missing selected-footprint library; ERC13→1 declared GND/PE warning. Strict DRC remains234unconnected/68provisional courtyards. Exact parts, real transformer/HF behavior, fault/supply corners, RETURN and populated chassis/tool access remain open; pre-existing D3–D6 contract/native mismatch recorded. [Evidence and next work](engineering/whole-amp/effects-loop/protection-review.md). FreeCAD1.1.4 native/STEP automation verified, not a completed chassis. Not fabrication-ready.

November 24 continuation: user now requires switchable 120/220 V in this build (FB-106 / DEC-015), targets approximately 25 W (FB-109), and supplied gold diamond-texture and TIG-bead/heat-colour panel alternatives (FB-107/108). Existing 220 V CAD is the baseline, not a qualified dual-voltage implementation. T03 logical grounding contract is complete: native cut-wire negative control proves the single declared GB1 connection; 231 native components / 599 connected pins and all PCB pad/path checks pass. Active CAD is unchanged. Physical earth hardware/current/continuity remains open. T04 nominal sweep and target refinement completed: 25.002 W fundamental at 1.767% modeled THD, about 3.07 V peak internally; 66 evidence checks pass. [Interpretation and next action](engineering/whole-amp/effects-loop/power-target-review.md): replace/qualify the ideal transformer (including nonphysical secondary DC) before accepting output/RETURN limits. T04 remains active; no physical output rating or fabrication release.


November 24 ordered execution (FB-103): [remaining-work queue](plans/renegade-working-prototype/tasks.md) now separates 18 tasks, acceptance evidence, owner choices and physical inputs. T01 baseline verified; T02 repaired 182 native schematic links on four PCBs with every non-path byte unchanged. Native reload, independent path/pad audit and idempotent recheck pass. Next T03: explicit protective-earth/signal-ground contract; then full-amp/RETURN envelope. Still 234 unconnected items and 68 provisional courtyards from the geometry-identical prior DRC; no new routing or fabrication release. Budget policy confirmed: economical, reliable guitar-amp parts without hi-fi premiums; no numeric cap. Actual drill dimensions remain deferred.


November 23 repair checkpoint: both original dirty/5 kHz timeout cases now complete the full 0.5 s run; all 12 heavy cases complete. The matrix reaches −135.094/+97.777 V internally. [RETURN headroom experiment](engineering/whole-amp/effects-loop/return-headroom-review.md) remains unqualified: the three-OPA462 candidate completes lower-frequency cases but both 20 kHz cases fail; no RETURN substitution adopted. [Local bypass/relay PCB repairs](engineering/whole-amp/pcb-measured-r/review/local-loop-review.md) adopted on Main, Control and Reverb, with Power unchanged and functional blocks preserved. Fresh strict DRC: 234 unconnected items (nine fewer), 68 provisional-port courtyard errors, no other native violations. Reverb alone has zero unconnected items. Hole geometry inventory matches the current circuit-pad contract, but lead/tolerance qualification, ground/PE bond and native UUID reconciliation remain open. Fit remains unqualified: reference speaker needs 283 mm versus received 270 mm aperture; final populated chassis, independent rear-cover removal and actual drill access still require checks. Not build-ready. Next: qualify RETURN recovery/mixing, replace provisional ports with exact connectors, consolidate physical boards without breaking functional blocks, and complete routing/assembled fit.

November 23 numerical correction: [EL34 model diagnosis and TI SEND-driver screen](engineering/whole-amp/effects-loop/solver-review.md) saved. Optional fractional-power domain guard resolves the first heavy-overdrive failure; checked nominal amplitudes change less than 0.00002%. Ten of twelve heavy cases complete; two dirty/5 kHz cases still time out. Internal FX_SEND reaches roughly −80/+66 V in one checked overload case. Six manufacturer-model SEND AC sweeps and four transients complete, including limited shorted-output cases; return recovery, fault protection and full-envelope qualification remain open. No native circuit/PCB mutation or fabrication release. Next: finish nonlinear/model qualification and protected HV return/mix design before routing the interface.

November 23 effects-loop execution: FB-101 authorized the reviewed plan. [First integrated simulation pass](engineering/whole-amp/effects-loop/review.md) saved 74 reference AC cases, 108 separate-SEND branch cases, four nominal transients and two timestep refinements. Corrected ideal-transformer feedback polarity; checked refined amplitudes agree within 0.046%. A simple return buffer changes wet level by −2.26/−6.88 dB and is not a transparent replacement. Separate SEND branch is promising in an ideal-follower model (maximum checked internal change 0.134 dB). One heavy-overdrive case still fails convergence. No native PCB/circuit change or fabrication release. Next: resolve large-signal model and return recovery/mix headroom, then exact parts and native integration.

November 23 effects-loop review: five-pass plan with independent research and review completed. Existing J3/J4 form a passive loop before spring send/mixing. Recommend retaining signal relays/MOSFET drivers; shared-ground optocoupler-plus-relay adds no system isolation. Qualify actual loop/PI voltage and all-setting dry/spring/wet transfer before selecting recovery; historical preamp-only peaks do not qualify ±15V headroom. [Reviewed plan](plans/effects-loop-optical-review/final.md), [DEC-014](brain/records/DEC-014-effects-loop-optical-review.md). No native circuit/PCB change, fresh simulation or fabrication release from this review. Next: matched baseline/interface fixture; protection, domestic stock and populated fit/tool access remain gates. Research plan and DEC-014 pushed to electric-guitar-amp as c57abe9; existing native work remains outside this research commit.

November 23 packaging concept: user prefers three PCBs (main audio, power supply, reverb), separating noisy power from tube audio. [Removable chassis concept](engineering/whole-amp/mechanical/review/three-board-chassis-concept.md) and editable diagram saved. Control remains a functional block; allocation and native consolidation are pending. Existing four native boards are unchanged. No populated fit, tool access, fabrication quote or noise qualification claimed.

November 22 clarification FB-089/090: **panel not released for manufacture**. Field wiring must use PCB-side connectors and insulated conductors; pot-side adapters are not required. Proposed insulated solder-lug pot harnesses need 10 PCB headers, 10 housings and 30 signal contacts before spares/shields. Exact wire/crimp, voltage, shielding, placement loops, populated fit and tool access remain qualification work. [Harness proposal](engineering/panel-harness/results.md).

Placement checkpoint: corrected socket-resistor instructions in board-plan.json: R36/R37 control-grid stoppers, R41/R42 screen resistors, R110/R111 cathode test resistors. [Component placement contract](engineering/panel-harness/placement-review.md) records complete bypass/relay return-loop checks and thermal separation. [China wiring evidence](engineering/panel-harness/china-wiring-evidence.md) rejects the reviewed 2.40 mm UL1015 construction for the 1.85 mm Molex contact limit. UL1330 alternatives remain candidates pending exact crimp and small-order qualification. Native PCB repair candidates remain unadopted; no fabrication release or new routing pass is claimed.

November 22 scope decision: retain 220 V / 50 Hz for the active electric build. Multi-voltage operation is deferred to a future handoff; no circuit or PCB change from this decision. Existing engineering holds and repair work remain. [DEC-012](brain/records/DEC-012-defer-multi-voltage-variant.md).

November 21 researched layout checkpoint: **all four PCBs remain held for fabrication**. Compared the supplied layout repository with primary manufacturer guidance and actual native boards. Three remaining simple-bend defects repaired; all four simple-bend screens now clear. Restored five ignored check types on Main/Power/Control. Normal and strict DRC now expose the same 68 missing wire-terminal courtyards; 105/39/99/0 unconnected items remain. All 444 circuit-pad mappings pass. Found a new C353 film-versus-required-ceramic bypass discrepancy for the TPS3808 candidate. Keep the four functional blocks; no automatic layer-count or ground-plane change. [Researched comparison](engineering/whole-amp/pcb-measured-r/review/external-guidance-comparison-2026-11-21.md), [repair checkpoint and next work](brain/records/VAL-019-layout-reference-and-bounded-repairs.md), [full audit](engineering/whole-amp/pcb-measured-r/review/requirements-audit.md). Next: resolve exact U3/bypass and local relay protection, stage placement and circuit interfaces, then current/insulation rules and routing. Populated cabinet fit and actual drill access remain unverified; tool measurements are deferred by the user. No fresh simulation or physical acceptance is claimed.

November21 copper/interference checkpoint: 90 right-angle reverb joins changed to pairs of 45-degree bends. Fresh Reverb native DRC has zero violations and zero unconnected items; all444 checked pad/net assignments match. Main/Power/Control retain243 unconnected items. Current capacity, junction geometry and EMI/RFI performance remain unqualified. Speaker reference requires283mm cutout versus received270mm; fit stays open. C60550V candidate rejected against63V requirement;100V C0G candidate recorded, native footprint and domestic sourcing pending. [Latest checkpoint](brain/records/VAL-017-copper-and-component-review.md).

November21 service/package checkpoint: received opening307–308×approximately53 mm and inside height383 mm recorded (FB-073/074). Revised staggered ten-control study has215×48 mm knob envelope; rectangular screen passes, physical/finger/curved-edge fit remains open. Six remaining selected packages now integrated, including C60210mm pitch and relocated C321. Native DRC: zero violations on all four boards under preserved project rules;243 unconnected items remain across Main/Power/Control. [Checkpoint and next work](brain/records/VAL-016-service-panel-package-checkpoint.md). Fixed-structure removable chassis proposal preserves the independent wooden rear cover and functional blocks; actual tool access and full assembly are not verified. No further ruler measurements requested at this checkpoint.

PCB support update (FB-071): flange beneath board must permit drill/driver access. Proposed metal support extends beyond the board edge; verify full chuck/body/bit approach and withdrawal before fixing flange width and screw positions. Tool envelope and access check remain open.

Rear-cover correction (FB-070): chassis/control-panel mounts must attach only to fixed cabinet structure, never to the removable rear wooden cover. Independent cover removal, screw access and assembly path are required; bracket geometry remains unverified.

November 21 cabinet photo intake: six original photographs archived and hash-verified. [Mounting/sightline review](engineering/whole-amp/mechanical/review/received-cabinet-photo-intake-2026-11-21.md) proposes flange/bracket-supported folded metalwork with independent rear-cover removal. User requests tube glow through the two oval rear slots where possible, with compartmentalized functional blocks preserved. No exact mounting elevation, slot geometry or sightline fit is established; next step is populated assembly placement and clearance review.

S1 confirmed November21: user confirms approximately270mm (27cm) speaker aperture, matching the drawing nominal. Earlier27mm wording was a unit error. Speaker bolt-pattern discrepancy, exact template/depth and assembled fit remain open.

Tank measurement November21: received-unit outer envelope now user-reported **149.5×60×36.5mm (T1/T2/T3)**, recorded with datums in the [mechanical register](engineering/whole-amp/mechanical/fit-register.json). Use this envelope for packaging; installed RCA plugs/cables, mounting-hole positions and complete assembly fit remain open.

November21 continuation: [118-case electric headroom review](engineering/whole-amp/electric-input-headroom/results/review.md) completed; keep original input without buffer. At nominal278V supply/1kHz, clean first-plateTHD is3.911% at1Vsource peak and15.358% at2V. Generic preamp fixture only; not a real-guitar clean-power specification or a fix for the unresolved full-amp transformer ringing.

[Pot-panel proposal](brain/records/DEC-011-pot-panel-proposal.md) now includes ten controls, exact pot/knob candidates, separate face/underside envelopes and a terminal interface. Current four board outlines cannot share one467×160mm plane. Repack only after the common assembly reserves speaker, six socket/tube service paths, magnetics, pots and wiring. User requested clearer measuring instructions; [illustrated guide and reply form](engineering/whole-amp/mechanical/review/measurement-guide-2026-11-21.md) defines the missing opening, aperture and tank measurements. Actual fit remains open.

Next electrical work: resolve supervisor-release/relay-gate corners, select remaining major parts and finish expression control. The [LV parts dossier](engineering/component-selection/evidence/electric-lv-parts-2026-11-21.md) supplies proposed alternatives; no semiconductor pin/topology substitutions were applied. R40 startup pulse qualification also remains open.

Electric input review November21: **retain the original tube input; no added buffer** for passive magnetic single coils/humbuckers. Fresh KiCad input export passes10 scoped connectivity/value checks; calculated low-frequency input resistance1.068M ohms in either channel. That input review did not change the native circuit. Subsequent PCB package work and scoped input headroom are recorded below; hardware noise/RFI remains unqualified. [Decision/evidence](brain/records/DEC-010-electric-input-no-buffer.md).

Branch scope: [Electric Guitar Amp](BUILD_VARIANT.md). Acoustic requirements/research below are retained context for the separate acoustic branch. See [build-split decision](brain/records/DEC-009-separate-electric-acoustic-builds.md).

Instrument-use clarification November20: review input compatibility and acoustic voicing for the two guitars described in [user-confirmed requirements](Renegade_Codex_Handoff.md#user-confirmed-requirements) before finalizing input and speaker parts. Pickup models remain pending; no circuit change or new simulation is claimed from this clarification.

Photo intake November 20: [six received tank/meter photographs and DT9205A instructions](engineering/whole-amp/mechanical/review/received-tank-photo-intake-2026-11-20.md) are saved. Label and IN/OUT identification confirmed. User subsequently reported 76 Ω IN / 235 Ω OUT on the DT9205A 2k range, with shorted tips indicating zero. Results and limitations are in the mechanical fit register. The measured-resistance rerun and four-board integration draft are now recorded in [the November 20 review](engineering/whole-amp/reverb-600/review/measured-resistance-results-2026-11-20.md). All eight scoped simulation checks pass; AC coil data and safe drive current remain unknown.

Updated November 21, 2026.

**Current hard constraint: yellow-tweed cabinet delivered.** User confirmed November19. All internal parts and board/chassis geometry must fit this actual unit. Earlier cabinet-stock/purchase questions are historical. PCB outlines are replaceable drafts; the board-only stacking illustration is not the chosen design. Both cabinet and tank are confirmed on hand. A-front and A-rear are user-reported467mm; B depth is user-reported160mm to the instructed rear-edge datum; both opposite speaker-hole spacings are user-reported294mm,18mm below the seller drawing. See the received-versus-drawing comparison. Datums/uncertainty are recorded in the mechanical register.

Current electrical edit surface: [received-tank revision600R-1](engineering/whole-amp/reverb-600/review/review.md). The18-sheet native schematic now implements attenuated send and passive dry/wet mixing for the confirmed600/2250ohm tank. Native check:230parts/597connected pins match;25modeled R/C values/endpoints agree; ERC zero errors plus retained GND/PE warning. Thirteen original amplifier sheets are unchanged. Latest measured-resistance run:18AC/12coil/6transient cases pass8 stated criteria. This is not full amplifier/tank/hardware qualification.

Exact-part coverage now tracks128groups/230references. Selected subset:44MPNs/134references/60groups. Dated priced-subset MOQ estimateRMB359.32 excludes two newly selectedMPNs with unverified domestic RMB prices. [Selected BOM](engineering/component-selection/selected-engineering-bom.csv) is partial. Seventeen exact packages are integrated across the two November21 waves; C602 now uses its selected10mm pitch. Main/Power/Control have105/39/99 unconnected items; Reverb0. All four have0 native DRC violations, and444pad/net checks pass. Board routing and cabinet fit are not complete. [Current check and limits](brain/records/VAL-015-electric-headroom-and-parts.md).

Historical Mable quote relayed by the user November12: cabinetRMB726,tankRMB100,shippingRMB100,totalRMB926. Arithmetic checked. Inside dimensions, explicit finish/tank identity and payment acceptance remain unconfirmed in this reply. See [quote record](engineering/cabinet-search/2026-11-12.md). No purchase authorized.

Expression-pedal operation confirmed November12: heel=dry,toe=faceplate REVERB setting,unplugged=normal knob operation. Wet-only control with audio kept inside the amp. [Requirements/work order](engineering/whole-amp/expression-control/requirements.md) saved; circuit/parts/native PCB implementation pending.

## Historical v0.4/v0.5 checkpoints — superseded by the active audit

The following routed-board and supplier-status statements describe earlier revisions. Current CAD is in `engineering/whole-amp/pcb-measured-r/`; current integrated circuit is in `engineering/whole-amp/reverb-600/`. Use the audit at the top of this file for present release status.

### Original amplifier plus solid-state spring reverb

The user's November 11 scope supersedes the added tube-reverb architecture: keep the original six-tube amp and cabinet choices, add solid-state spring drive/recovery, a faceplate knob that adds wet to constant dry, and a PCB. [DEC-007](brain/records/DEC-007-original-amp-solid-state-reverb.md) records the decisions.

The [v0.4 engineering package](engineering/solid-state-reverb/README.md) includes an 18-sheet native schematic/PDF, 247-row engineering BOM including hardware, build plan and routed 160 x 100mm reverb daughterboard with manufacturing previews. Integrated pin checking covers 229 references/595 connected pins; ERC has zero errors and one retained GND/PE alias warning. The reverb board has 45 fitted components, 115 connected pads, and zero native DRC, unrouted or schematic-parity issues. TI-model AC analysis confirms dry gain is independent of reverb level/mute within the scoped fixture. See [VAL-011](brain/records/VAL-011-solid-state-reverb.md).

Recovered manufacturer drawings for the preferred Mable 5E3 shell show 508mm width, 420mm height, 215/242mm top/bottom depth and 312mm top-control opening. The China supplier still lists the exact cabinet; stock, current material, delivered quote and usable assembled fit remain unconfirmed. Cabinet choice is unchanged.

**Not released for construction or ordering.** Exact HV standby/fuse selection, full chosen-component amplifier simulation, actual tank/parts, chassis fit and physical testing remain open. At v0.4 only the reverb daughterboard was routed; the subsequent v0.5 section below records the routed Main, Power and Control drafts. Prior drafts/source remain preserved. For current work use `engineering/whole-amp/pcb-measured-r/` and `engineering/whole-amp/reverb-600/`; preserve this earlier package as history.

## Historical v0.5 whole-amplifier checkpoint

The user subsequently required PCB coverage for the whole amplifier. Active work is now in [engineering/whole-amp](engineering/whole-amp/README.md), preserving v0.4. Main, Power and Control board projects and native assembly schematics exist alongside the earlier Reverb board. All three new boards are routed and pass native DRC with zero violations, unconnected items or schematic parity issues. Assembly ERC is clean. A separate integrated v0.5 schematic/PDF, development BOM, terminal schedule and build plan are saved; its electrical pin partitions match v0.4. Parts, functional layout/thermal review, simulation qualification and cabinet fit still prevent a build-ready release.

Full signal-path OP/AC, four successful large-signal cases and24 supply stress cases have been run with explicit model assumptions. Overdrive screen dissipation, dry-path clipping and dirty-channel transient convergence are tracked in the simulation report. November12 numerical changes resolved completion of the dirty20mV/200mV baseline cases. A subsequent combined passive-dry/attenuated-send and4.7k-screen candidate completes80ms at100ns step: nominal screen4.14–4.16W and reverb input1.65Vpeak, plus18AC cases with dry-control independence. Subsequent waveform review found~412kHz ringing and17.5% mix-peak sensitivity when halving the timestep; therefore the transient is not numerically qualified. A separate ideal-transformer low-frequency reference completes80ms; a5ms timestep comparison agrees within0.0055% on mix peak. Its225.77mA B+ current/47.29W ideal load result requires larger-magnetics quote options, not a claimed real output rating. Real-transformer HF behavior remains unqualified. No native circuit update or high-line/actual-part qualification is claimed. See [simulation limits](engineering/whole-amp/simulation/README.md).

The user authorized the prepared supplier inquiry and selected admin@goodgaryapps.com. It was sent to Mable and verified in Sent at06:22 on November11. [Contact record](engineering/whole-amp/evidence/supplier-contact-log.md). No purchase or design upload. Mable replied November11: USD120 cabinet plusUSD10 Shanghai shipping, and8EB2C1B supply possible, but dimensions offered only after purchase. The user requires dimensions before payment and explicitly wants yellow tweed, not black. The cabinet/tank follow-up was sent and verified in Sent November12 at03:23, requesting dimensions before purchase, RMB via WeChat Pay/Alipay and Shanghai delivery; see engineering/cabinet-search/mable-dimensions-followup.txt. [Alternative cabinet research](engineering/cabinet-search/2026-11-12.md) retains the historical Hanlongjia black-cabinet lead, excluded by the user’s yellow-tweed requirement. Mable’s yellow5E3 listing remains the chosen candidate; internal fit remains unconfirmed. Taobao browser search was policy-blocked.

## Historical October 4 work

## Current milestone: one working prototype in the box

## Updated schematic draft created

The user clarified that “Updated schematic” means **create the revision**. The [v0.3 wired native KiCad draft](engineering/updated-schematic/README.md) now has 15 sheets, 204 component references and electrically connected clean/dirty, phase/output, 220V/50Hz mains/control supplies, tube spring reverb and debounced toggle/reset/relay circuits. A separate 11-sheet source baseline and project-local library are preserved alongside it; the imported source and starter remain unchanged.

Fresh native exports and register-to-netlist pin checks pass. Revised ERC has zero errors and one retained GND/PE bond warning; baseline has zero errors and two deliberate net-alias warnings. Preliminary ngspice bias and RC/ideal-Schmitt runs exposed and corrected an insufficient-negative-bias proposal. Corrected nominal reference bias range is approximately -33.6 to -48.1V. This is scoped reference evidence, not selected-component amplifier or safe-bias validation. See [VAL-009](brain/records/VAL-009-updated-schematic-draft.md).

Exact build magnetics/tank/parts, independent source review, nonlinear audio/reverb/integrated simulation, fuse/HV switch stress, relay pops, pedal jack behavior and actual cabinet fit still need review. No fabrication, procurement or energized build is released. The native schematic is the edit surface for follow-ups.

At the user’s request, all fourteen circuit sheets have been redrawn with continuous wires, conventional circuit placement, standard grounds and 71 sheet-interface labels. Fresh native component-value /reference /pin-partition comparison matches v0.2 exactly; ERC retains zero errors and only the existing ground/earth alias warning. The prior label layout is archived. See [VAL-010](brain/records/VAL-010-wired-schematic-redraw.md).

## Prototype milestone context

The user clarified that the first plan is one working prototype that fits the chosen box. The [active prototype plan](plans/renegade-working-prototype/plan.md) now routes source recovery and cabinet measurements into a reviewed fit layout, electrical/physical design, quantity-one procurement planning, staged construction and final in-cabinet testing. It has eight delegable packages; none has been dispatched by this scope correction.

The preferred Mable 5E3 shell remains unverified for fit. The original PPTX is now received and visually inspected; actual cabinet/chassis geometry is still required. The source BOM establishes four 12AX7s and two EL34s before added reverb. The user accepts top-mounted or front-facing main controls; final orientation depends on fit/access/cost. Output target remains unresolved. No prototype price or hardware acceptance has been established.

## Context recovered

- Shared chat: [Modify Amp Schematic Reverb](https://chatgpt.com/share/6ac1cdb0-a724-83e9-9599-a2902e65a795).
- `CHATGPT_CONVERSATION.md` contains the seven turns returned by the accessible conversation record plus the opening request from the shared page. It does not include original uploaded file contents, screenshots, or a guaranteed complete history.
- `Renegade_Codex_Handoff.md` is present and has been read.
- `Renegade_KiCad_Library_Starter.zip` and the extracted `Renegade_Library_Starter` directory are present. Existing files were preserved.
- `Renegade Tube Amp.pptx` was supplied October 4, 2026. Three embedded schematic/BOM images were extracted byte-for-byte and inspected; the original remains unchanged.

## Starter audit

The starter contains its preview project/schematic, custom symbol library, project library table, documentation, and verification script. The project table references `${KIPRJMOD}/libraries/Renegade_Custom.kicad_sym` under the `Renegade_Custom` nickname.

The supplied `docs/Validation.txt` reports earlier generic structure checks and explicitly says KiCad application loading, native parsing, rendering, ERC, DRC, and simulation were not run. Those historical reports are not fresh validation by this chat. No engineering checks have been performed here.

On October 4, the newly installed MCP server successfully exported the preview schematic to SVG through the installed KiCad CLI, with the source unchanged. This establishes the tested export route only; visual review and electrical checks remain pending.

## KiCad MCP installed

The user-specified `mixelpixx/KiCAD-MCP-Server` stable v2.8.2 is also installed and registered as `kicad_mixelpixx`. Its build, prerequisites, MCP handshake, 244-tool catalog, preview component query and 223-library query passed; the preview source hash is unchanged. Compatible runtime dependency updates leave zero production npm audit findings. Existing Codex settings and the Konnect server were preserved. Restart/reload Codex to load this added server; board mutation and live IPC remain untested. See [VAL-008](brain/records/VAL-008-mixelpixx-kicad-mcp-install.md).

KiCad Agentic MCP (`konnect`) v1.2.0 is installed as a native Apple Silicon binary and registered globally with Codex as `kicad`. Its download digest, stdio initialization, 21-tool startup catalog, preview-project metadata and direct schematic SVG export were checked. KiCad's API is enabled for the next launch. Restart/reload Codex to load the new server; live PCB access requires an open board in KiCad and remains untested. The gateway export route timed out in one check; the direct loaded-tool route succeeded. See [VAL-002](brain/records/VAL-002-kicad-mcp-install.md) for evidence, backups and limitations.

## Original source inspected

After the user's “Updated schematic” message, a fresh comparison found a changed PowerPoint archive hash but identical schematic/BOM image bytes, order, transforms and cropping. No revised circuit content was found in that file; the reason for the package change is unknown and prior intake evidence is preserved. See [VAL-007](brain/records/VAL-007-source-revision-comparison.md). The user subsequently clarified creation of the revised schematic, now documented above.

The missing-source dependency is resolved. [Source inspection](sources/original-ppt/inspection.md) maps all three slides and records the original circuit sections, tube count and part identities. The [as-printed BOM](sources/original-ppt/bom-as-printed.csv) contains 50 source groups with explicit conflicts/unknowns; it is not a procurement release. Native baseline capture and detailed connectivity/rating reconciliation remain pending. See [VAL-003](brain/records/VAL-003-original-ppt-intake.md) for scoped intake evidence.

## 220 V refactor and simulation requirement

The user requires every mains supply to be refactored for 220 V / 50 Hz and simulation with chosen components. P04 now includes matched-model block and integrated analyses before board release. The [simulation contract](simulation/requirements.md) defines model provenance, load/tolerance/startup cases and reproducible evidence. Manufacturer checks identify the source 272FX as 115 V / 60 Hz and the 1650F as a 25 W rated component; neither establishes the redesigned amp's measured power. Bundled ngspice 45.2 was qualified through KiCad's native Python with analytic DC and RC transient checks; see [VAL-004](brain/records/VAL-004-ngspice-qualification.md). Actual component selection, native baseline netlist and amplifier runs remain pending.

## User design imperatives reviewed

All seven supplied text files were read: 364 overlapping numbered items. The [review](<Design Imperatives/review/REVIEW.md>) records applicability and targeted primary-source checks; the originals remain unchanged with hashes in the inventory. Main findings are a mismatched tube-grid citation, a missing second heater datasheet, conditional device/topology rules, and the need to derive numerical circuit/layout/acceptance limits. The planned supply cases now include the verified normal upper boundary of 235.4 V while retaining 242 V as extra engineering stress.

The [prototype checklist](<Design Imperatives/review/prototype-checks.csv>) consolidates 20 evidence areas, all initially pending. It is linked into the active plan and engineering brain via [VAL-006](brain/records/VAL-006-design-imperatives-review.md). This is a document/applicability review with selected citation checks, not verification of every citation, component selection, amplifier simulation or passing hardware tests.

## Future build and sales reference

The requested five-times-skill-plus run is complete: plan-only versions v1 through v4 and [final.md](plans/renegade-five-unit-build/final.md) are saved as future references, rather than the active first milestone. It includes delegable steps, free software/automation limits, sourced PCB/speaker/cabinet/panel leads, an illustrative five-unit budget and a separate commercial/demand branch. The preferred Mable 5E3 shell is only a candidate: dimensions, stock construction and delivered quote remain unresolved.

Preferred-shell cash scenarios are approximately ¥23,115/37,440/63,750 for five, with unpaid owner labor and existing equipment. These are allowances, not landed BOM quotes, and exclude unquoted commercial testing/taxes. No demonstrated buyers or achievable sale price have been established.

Two discoverable skills were created under /Users/appleadmin/.codex/skills/: circuit-design-skill-ladder and physical-design-agent-ladder. Both pass the skill metadata validator. KiCad CLI 10.0.6 was located; research confirmed export/check capabilities and version-specific API limits. No amplifier schematic, PCB or cabinet has been engineered or released in this planning run.

Independent planning dry runs exercised both skills. The circuit run produced a checked task card and correctly blocked fabrication on missing evidence; the physical run detected missing fit evidence and revision mismatch. Its feedback clarified stage-specific deliverables, field requirements and coordinate conventions in the physical skill. These are workflow checks, not hardware validation.

## Supporting instrument: tube matcher design

The user requested a plug-in matching/binning tool, BLE result transfer to macOS, and/or a Raspberry Pi with integrated benchtop display, then explicitly corrected EL84 to **EL34**. [Design v0.1](engineering/tube-matcher/design.md) defines a one-tube-at-a-time EL34/12AX7 instrument: Pi display/inventory, separate measurement controller, independent HV protection, socket cartridges, regulated electrode tests, uncertainty-aware pairing and traceable bins. [DEC-006](brain/records/DEC-006-tube-matcher.md) records the scope and proposals.

Source-linked system/interfaces and reproducible calculations are prepared; [VAL-005](brain/records/VAL-005-tube-matcher-calculations.md) records 13 numerical checks, proposed profile range/anchor arithmetic, a clean module-contract check and successful brain catalog regeneration. No hardware, circuit simulation, native schematic/PCB, working firmware/UI/BLE, procurement release or actual tube measurements are completed. Generic ≤250 V comparison profiles do not establish matching at the amplifier's eventual operating voltages; those points remain unresolved. Audio noise and microphonics require a separate qualified fixture. This supporting design does not change the prototype milestone or approve the amplifier circuit.

The supporting matcher also has an [app/data contract](engineering/tube-matcher/app-data-contract.md) and explicit synthetic import example for a proposed Mac inventory/history application. Records can be retained locally on the Pi and synchronized over resumable BLE or file import; working app/transport implementation remains pending.

## Implementation priorities

The user explicitly authorized Claude delegation for product specifications and related sourcing research. [DEC-002](brain/records/DEC-002-combo-shanghai-automation.md) records the preference and evidence expectations; this authorization update did not dispatch a research task.

The structured engineering brain is initialized under `brain/`. Its contract defines evidence/status handling and ongoing capture; its generated catalog routes to schematic, BOM, component, PCB and manufacture guidance. Start at [brain/INDEX.md](brain/INDEX.md). No amplifier circuit is validated by creating this knowledge base.

1. Reconcile source ambiguities and establish prototype targets while obtaining actual cabinet/chassis geometry; source receipt and initial visual inspection are complete.
2. Validate the starter using the located KiCad CLI and rendered output; establish circuit targets and a reviewed component-envelope fit layout.
3. Recreate and simulate the source baseline; select actual parts and co-design/simulate the complete reverb, 220 V / 50 Hz supplies and switching against component and packaging constraints before board release.
4. Prepare quantity-one costs and reviewed fabrication files, then build and test one complete combo in its box after the required approvals and electrical review.

## Additional Mable catalogue screen — November12

[Review](engineering/component-selection/evidence/mable-catalogue-review-2026-11-12.md) identifies socket/retainer and alternative choke leads. The stocked3.6k JCM800 transformer does not match the7.6k requirement. RFQ expanded with exact compatibility and expression-pedal questions; not sent. No procurement or PCB release.

## November15 parallel selection pass

[Reviewed results](engineering/component-selection/parts-sprint-2026-11-15.md) add32 fitted positions:19resistors,6capacitors,3relays,4diodes. Current total34selectedMPNs/95references/44groups. MOQ subset estimateRMB324.47; dated inventory retained. Exact operating envelopes and remaining qualification/fit checks are documented. Native boards unchanged; no procurement release.

## November19 cabinet and tank fit screen

All three cabinet drawings re-inspected. [Mechanical review](engineering/whole-amp/mechanical/review/fit-review.md) and canonical [fit register](engineering/whole-amp/mechanical/fit-register.json) now record the312mm speaker bolt circle,270mm cutout,204mm offset speaker center and8mm baffle-attachment dimension conflict. The Celestion Seventy80 candidate has297mm PCD and does not fit the unchanged holes. Four current boards total109900mm², exceeding the109220mm² exterior top footprint for a single-plane layout. A two-plane board-only concept remains unqualified in3D. Six tubes, final magnetics, populated heights, speaker depth and tank installation still prevent assembly fit release.

[Tank evidence](engineering/whole-amp/mechanical/review/tank-specifications.md) identifies conflicting Mable MAGT0037/MAGT0046 descriptions. MAGT0046 mini description600/2250ohm contradicts its3spring chart800/2575ohm; dimensions also differ. Do not treat earlier MAGT0046 candidate identity as verified8EB2C1B equivalence. Original Accutronics reference data found, including3.1mA recommended AC drive; not a Mable maximum rating. Focused supplier clarification prepared, not sent. Native boards untouched.

November19 arrival clarification: user confirms BOTH cabinet and reverb tank are here. Exact tank label and basic actual cabinet clearance checks remain to capture. Provide simple ruler/tape instructions; no volume measurement is needed.

## November19 seller-confirmed received tank interface

User relayed seller confirmation:3springs,input600ohm,output2250ohm,medium decay,input insulated/output grounded,no lock,horizontal/open-side-down. This supersedes800/2575 as the tank design basis. Tank and cabinet are already on hand. The reply does not establish exact body dimensions, DC coil resistance, impedance test frequency or drive current; do not infer them from a similar model code. Historical800/2575 simulations are reference runs, not verification of this tank. Record: engineering/whole-amp/mechanical/review/tank-specifications.md. Continue physical identification/low-level characterization, not repeated datasheet inquiries.

## November20 ICM and live feedback checkpoint

Project-wide [materials map](brain/catalog/WORKSPACE.md), [feedback trail](brain/catalog/FEEDBACK.md), complete visible-file inventory and folder contracts now route the existing project in place. [DEC-008](brain/records/DEC-008-continuous-project-memory.md) establishes ongoing capture during active sessions. Native engineering/source files are preserved; no electrical design or release status changes from this record work. The first live measurement was captured immediately: see [fit register](engineering/whole-amp/mechanical/fit-register.json). Follow the [measurement card](engineering/whole-amp/mechanical/review/measurement-guide.md) for C.

November20 A/B/C comparison complete: engineering/whole-amp/mechanical/review/received-vs-drawing.md. Use received294mm speaker mounting pattern for screening; historical312mm drawing-only rejection is superseded for the delivered unit. Complete speaker and assembly fit remain open.

November20 speaker-pattern cross-check: top and bottom adjacent pairs both reported210mm, alongside294mm opposite diagonals. Keep these independent readings; vertical pairs remain to measure. Do not force a square or average into a new mounting diameter. See mechanical register/comparison.

November20 measurement reconciliation: right vertical also210mm; top/bottom/right adjacent readings suggestapproximately210mm square and297mm calculated diagonal, versus294mm tape diagonals. Neither diameter is exact-fit approval. Stop repetitive tape refinements; proceed with preliminary screening and final template/trial-fit verification. See mechanical comparison.

November20 tank identification: user transcribed M8EB2C1B and R2610270015. Mable MAGT0046 specification page and dimensioned drawing saved; prose matches seller600/2250ohm. No full exact-unit electrical datasheet located; model string reused on conflicting listings. See mechanical/review/tank-specifications.md.

November20 tank characterization plan saved: engineering/whole-amp/mechanical/review/tank-characterization-plan.md. Multimeter can establish coil DC resistance; controlled low-level AC testing establishes impedance at recorded conditions. Guaranteed current rating is not inferred from these measurements. Actual tests remain pending; no equipment purchase.

## Panel connector checkpoint — 24 November 2026

[VAL-035](brain/records/VAL-035-panel-connector-interface-audit.md) records ten circuit-derived pot interfaces (thirty terminals), preserving block ownership. Two existing pot-to-pot nets need Main-board nodes for individual PCB plugs; current wire pads/generic JR4 are not the completed harness. Manufacturer tooling evidence adds the missing 1.42 mm minimum insulation diameter and resolves tool/contact applicability. Native board hashes are unchanged; nominal candidate drilling and mapping controls pass. Exact wire, full mating geometry, fault-voltage review, Shanghai procurement and physical assembly remain open. Continue connector qualification and three-board integration while the transformer inquiry awaits sending approval; no mail/order sent.

November 24 wire/contact checkpoint: [VAL-036](brain/records/VAL-036-wire-contact-tolerance.md) adds four full-tolerance wire screens. Shanghai Shenyuan stranded 24 AWG fits the proposed contact/tool diameter range; 20/22/26 AWG alternatives fail. Exact small-order identity, Shanghai delivery, crimps and per-net insulation/cable loading remain open. The exact RS China precrimp lead is unavailable; no substitution adopted. Native board hashes and circuit mapping remain unchanged; scoped ICM/checks pass. Continue harness qualification and populated three-board integration. No manufacturing release or order.

November 24 cable-loading checkpoint: [VAL-037](brain/records/VAL-037-panel-cable-loading.md) records 36 baseline settings, 504 loaded cases, eight individual-pot comparisons and two frequency-grid refinements. High-impedance treble/volume/gain/master paths require placement close to their associated circuitry; 10 pF per lead already exceeds a proposed 1 dB budget at many settings. No physical cable-length allowance is inferred. RC/topology controls, input/native preservation and scoped ICM checks pass. Actual cable matrix, insulation/fault limits, independent control corners and RV9/RV602 remain open; preserve three-board/block architecture and rear/drill access. No new buffer, wiring adoption or release.

November 24 remaining-branch checkpoint: [VAL-038](brain/records/VAL-038-remaining-branch-repairs.md) adopts one Power and three Control repairs: twelve shortened segments and eight tangent arcs, preserving widths, nets, pads, drills and component/mounting geometry. Native DRC/open-net findings unchanged (Power12/39, Control13/79); socket/netlist/drill checks and scoped ICM pass. All four boards now have zero flagged right-angle endpoint branches outside pads/vias; full corner/current review remains open. FreeCAD board/socket native and STEP diagnostics refreshed successfully, but populated three-board/chassis and full drill access remain unqualified. No new purchasing dependency or fabrication release.

November 24 power-film checkpoint: [VAL-039](brain/records/VAL-039-power-film-sourcing-and-tolerance.md) adds an exact Panasonic fallback with RS China stock/price and delivery-policy evidence. Four cost RMB415.40 including tax at the observed tier. Nominal native pitch matches, but a permitted rigid-lead tolerance witness fails1.8mm holes; four maximum-body gaps are9.05mm against10mm recommended. CRC compatibility remains unresolved. Read-only package checks/controls pass; no native change or part adoption. Next: insertion/terminal/support specification and power-block placement, while full drill access remains pending beyond46mm chuck. No fabrication release.

November 25 RETURN supply checkpoint: [VAL-040](brain/records/VAL-040-return-supply-diagnostics.md) reproduces both original 20 kHz failures and records a 50 Ω rail-isolation candidate retaining the 100 nF bypass. Ten regression cases and two half-step refinements complete; modeled 20 kHz gain error is about −0.2815 dB, refinement amplitude change below 0.00787%. The evidence audit and scoped ICM pass; native boards and functional blocks are unchanged. This is an unadopted simulation reference: integrated dry/spring/wet behavior, actual supply, protection, heat, sockets and Shanghai purchasing remain open. Next: compare a costed discrete recovery stage using the current loaded-output envelope. Full drill access still needs body/bit dimensions beyond the measured 46 mm chuck. No manufacturing release.

November 25 RETURN behavior checkpoint: [VAL-041](brain/records/VAL-041-return-port-behavior.md) completes 324 direct circuit configurations across 36 control combinations. The port calculation agrees within 1.675e−9 relative error; 382 evidence checks and scoped ICM pass, with native boards unchanged. A fixed-output-impedance buffer changes both dry and wet gains; fixed resistor/trim choices cannot preserve the original control-dependent wet behavior. [Three signal-path options](engineering/whole-amp/effects-loop/signal-path-options.md) were requested in FB-121 before choosing. No option is approved; continue independent device/source qualification and envelope work. All through-chassis scopes remain open.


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

## 25 November 2026 — reusable block documentation requirement

DEC-018/FB-128 adds a required final library of functional-block datasheets and a compatible-interface matrix for reuse in future amplifiers. The template and evidence/acceptance contract are established at engineering/functional-blocks/; final populated sheets remain pending the completed design and corresponding validation.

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

November25 current-budget and reference checkpoint (VAL-069):12 source-bound passive reverb cases support increasing the working auxiliary allowance from50 to70mA per rail before R619/R620. Updated72-case supply screen and four refinements complete;42 cases still flag limits. Independent checks and scoped ICM pass; copper ampacity and actual tank drive remain unqualified. Five additional trace-width articles are assessed with context-specific corrections in DEC-020. FB-137/138/139 record mode-specific fuse qualification, bounded tank tests and a Mac USB-interface shortlist; no purchasing or physical measurements. Native blocks/CAD/chassis unchanged. Next: exact components/transformers, all-board current budgets, protected tank fixture and populated fit/drill-body measurements. [Evidence](brain/records/VAL-069-reverb-current-allocation.md).

## 25 November 2026 — VAL-070 R605 package correction

R605 now uses the documented FMP200 conditional envelope and0.9mm holes at15.24mm pitch; local routing avoids existing ground/control paths.240 components/145 nets and all18 schematic page rasters remain unchanged. Reverb DRC0/opens0; all54 other footprints and chassis mounts preserved. Two R605 holes move/grow and one0.4mm via is added. The conditional7.2mm component-height envelope is saved for populated fit. Direct18Vrms resistor stress fails at100C; hot/fault/purchasing qualification remains open. VAL-069 and72 supply cases/four refinements rerun unchanged, with42 supply flags retained. Scoped ICM passes. See [VAL-070](brain/records/VAL-070-r605-package.md). Next: remaining power parts/legacy FMP200 holes and driver fault/thermal limits, then populated three-board fit. Objective6 is not complete; no fabrication release.

## November25 FMP200 hole checkpoint (VAL-071)

Corrected 13 Main/Power FMP200 packages: 26 holes now0.9mm, pads1.8mm, with matching pad-end courtyard/silk clearance and corrected rating tags. Manufacturer maximum lead0.6mm leaves0.2mm diametral allowance at proposed finished-hole minimum0.8mm. Native-tree and drill comparisons, all22 unchanged source files and disposable baseline replay pass. Existing DRC/open counts remain Main43/105 and Power12/39; no new findings. Refreshed socket and mechanical inventories use current native hashes.

This is package/insertion verification, not thermal/fault or populated-fit approval. Assembly standoff/height, supplier fabrication tolerance, remaining routing, three-board consolidation and actual drill-body/bit access remain open. Next: applicable per-part stress ratings and package envelopes, then chassis packing with known obstructions. Objective6 is not complete.

## November25 rating/BOM reconciliation (VAL-072)

R304/R314 were present in the native/source circuit but absent from central parts coverage. Added P133 and the existing RT0603BRD0710KL candidate to the registers and regenerated the selected subset. All240 physical references now have coverage. BOM generation rejects missing/duplicate references and explicit source-MPN mismatch; three negative controls pass. The rating worksheet lists applicable checks for every part.

R304/R314 bounded dissipation2.8125mW each is below the manufacturer64.706mW allowance at an assumed100°C; no package enlargement is needed for that bound. No native circuit/layout changed. Dated supplier stock is preserved, while ambiguous order increments and unknown price remain unknown. Full part stress/fault/thermal qualification, unselected parts and populated three-board chassis/drill access remain open. Objective6 remains active.

The staged-input test also rejected stale P093/C605 selection metadata. Reconciled the already-native CC1206JRNPO0BN331 using the existing manufacturer dossier and verified source/schematic/PCB identity; replaced a nonexistent working evidence pointer. All native hashes remain at c006f05; this is register correction only.

## November 25 regulator socket and cooling boundary (VAL-073)

Primary Mill-Max contact guidance now supports an explicit rectangular-lead diagonal and replacement check. ST's published lead tolerance gives 0.7762–1.1245 mm effective diameter. Contacts #34/#36/#18 do not cover the full range; #34 additionally raises the minimum acceptable replacement after a larger lead is inserted. The checker passes its evidence/arithmetic and replacement negative/positive controls, while qualification correctly remains failed. No socket selected, socket exception, native change or new stock claim.

Current auxiliary-supply results imply 4.286827 W maximum conditional shared heat and at most 7.3961 °C/W sink-to-ambient at assumed 60 °C local ambient under the existing target/interface assumptions. This is a cooling requirement, not a verified sink or populated fit. Next: qualified flat-lead socket/package pair and heatsink insulation/fastening/extraction geometry, then three-board packing. Drill body/bit measurements remain pending. [Evidence](brain/records/VAL-073-regulator-contact-tolerance.md). Objective 6 remains active.

## November26 selected rectifier integration (VAL-074)

D3–D6 now consistently use the already-selected BY255P-E3/54 and manufacturer-sized DO-201AD footprint. Eight holes are1.7mm; four supporting placements and17 scoped route segments are corrected without changing functional blocks, mounts or outline. All145 net groups,20 other native files and17 other schematic page rasters are preserved. ERC1 and PowerDRC12/39 opens remain unchanged; no new finding. Mechanical inventory and maximum package envelopes are refreshed.

Pulse/thermal and actual-transformer qualification remain open; prior generic simulations do not establish BY255 performance. Three-board consolidation, remaining routing and full drill-body/bit access are still required. [Evidence](brain/records/VAL-074-rectifier-package-integration.md). Objective6 is incomplete; no fabrication release.

## November26 heater-divider rating boundary (VAL-075)

4,032 DC corners and eight RC startups expose a gap in the earlier normal-only R506 screen: C505 short can exceed both its500V continuous rating and100°C derated power. P111 is held for correction. Three higher-rated/series alternatives pass that bounded resistor case, but lower-divider open and feed-short faults also need heater-reference protection review. Native circuit/boards remain unchanged. [Evidence](brain/records/VAL-075-heater-divider-rating-boundary.md). Next exact tube heater-cathode limits and the complete local correction, then sourcing/package/fit. Objective6 is incomplete.

## November26 heater-interface and journal checkpoint (VAL-076 / DEC-021)

38 generic-model cases complete;14 have an empty shared heater-reference interval under the declared conservative JJ tube limits. Two longer/finer runs reproduce the result. Independent114-window audit and22 native hashes pass; engineering qualification remains false. The existing33.177kΩ nominal reference also exceeds the reference EL34’s20kΩ limit. Separate heater groups plus a bounded preamp rail/reference are candidates only; the355V preamp case prevents treating group separation alone as a cure. No native change or fabrication release. [Evidence](brain/records/VAL-076-heater-interface-boundary.md).

User FB-142 assigns an ongoing Luna journal owner for a future design guide/build post series. [Design journal](docs/design-journal/README.md) now covers VAL-070–076 with source-linked problems, options, decisions, checks and physical-build placeholders. AGENTS.md and DEC-021 preserve the continuation workflow; older backfill remains queued. Next: complete the least intrusive heater-reference envelope and continue part stress/selection, routing and populated three-board fit. Objective6 remains active.

## November 26 — power packaging and mathematical history (VAL-077)

Four independent five-pass reviews completed for capacitor fit, bottom power enclosure, Alien Method alternatives and combined synthesis. Conditional first comparison: lower bulk/screen power, upper local stage filters and initially upper output transformer. No native change or verified fit. Exact parts/common geometry, heater/bias/control seam, two-module PE/discharge, tank pickup/acoustics, structure and tool access remain open. Six balanced cards and two conditional protocol slots establish a plan, not experimental success. Source/card hashes and reproducible arithmetic retained;16 nominal/hypothetical calculations plus capacitor package/array geometry are linked to step-by-step Luna mathematics under DEC-022/FB-148. Historical math backfill remains queued. See [VAL-077](brain/records/VAL-077-power-packaging-review.md) and [combined plan](plans/power-packaging-synthesis/final.md). Next: source-bounded allocation/common populated geometry and current electrical interface faults; no fabrication release.

November 26 document checkpoint (FB-149–151): [Current engineering reader](docs/engineering-reader/index.html) provides HTML reports, local KaTeX and vocabulary keys. [Calculation history](docs/design-journal/calculations/current-power-packaging.html) links inputs, equations and choices. Legacy history remains retained. The complete assembly is not proved to fit or operate; exact parts, heater-reference corrections, routing and populated fit remain build holds. No automatic additional review cycle.

## November26 preamp pass-stage model boundary (HD-006)

18 reference fixtures,54 DC sensitivity cases,2 fault probes and4 completed startup diagnostics are recorded.421 evidence checks pass; the candidate does not. Pass short gives265.06V regulator differential and−255.09V gate-to-source, beyond device applicability. The reference model excludes loop/temperature and the other semiconductor models remain simplified; startup is not stability proof. Native files remain unchanged. See [HTML report](engineering/component-selection/heater-divider-rating/pass-review.html) and [Luna journal](docs/design-journal/chapters/preamp-pass-model.html). Next: independent fault interruption and reverse-current protection, exact parts and thermal/socket qualification, then populated fit. Objective6 remains active and incomplete.

## November26 series pass protection boundary (HD-007)

Dual-pass DC candidate:270 seeded cases keep the sampled single-pass-short regulator differential below18.784V;100k preload restores minimum regulator current above5.583mA. Unseeded probes with6.14/8.87mA current-balance errors are rejected. A regulator-short probe still gives437.93V output, so independent absolute output protection remains required.2,471 evidence checks pass; exact parts, full fault/dynamic/thermal qualification and native adoption remain open. See [HTML report](engineering/component-selection/heater-divider-rating/series-review.html) and [Luna journal](docs/design-journal/chapters/series-pass-protection.html). Next: absolute output detector/control path and reverse-current handling, then populated fit. Objective6 remains incomplete.

## November26 absolute protection control authority (HD-008)

192 forced-on DC cases reject an upper-reference shunt (312.242V;2failures). Direct gate-reference sinks stay below276.273V with2.733mA maximum sampled demand. A necessary TL431BI tolerance calculation has no trip window between292.156V normal and300V ceiling.933 evidence checks pass; no automatic detector, physical qualification or native adoption. See [HTML report](engineering/component-selection/heater-divider-rating/absolute-review.html) and [journal](docs/design-journal/chapters/absolute-protection-authority.html). Next: exact detector versus lower setpoint, bounded drive/supply, dynamic and reverse-current checks, then populated fit. Objective6 remains incomplete.

## November26 precision detector and setpoint candidate (HD-009)

512 DC cases,64 threshold endpoints,6 wrapper fixtures and4 AC sweeps support a conditional267.11V candidate. Allocated trip290.079–297.135V leaves4.655V normal and2.865V ceiling margins; tested small-signal change stays below0.1dB.4,427 evidence checks pass. Ideal monitor supply, continuous controller and generic actuator remain model boundaries; no native adoption or physical qualification. [Report](engineering/component-selection/heater-divider-rating/detector-review.html) and [journal](docs/design-journal/chapters/precision-detector-setpoint.html). Next: large-signal headroom/output power, real monitor supply and fault response, reverse paths, then exact parts and populated fit. Objective6 remains incomplete.

## November26 large-signal setpoint comparison (HD-010)

16 nonlinear1kHz runs complete;205 independent evidence checks pass. At267.11V and the same near-target inputs, clean24.495→24.197W and dirty24.432→24.070W, with5.6–5.7%THD. Low251.881V cases give23.391/23.121W; two refined runs agree within0.033%power. This retains the approximate output scale in the generic model, not a clean25W rating or real-supply qualification. [Report](engineering/component-selection/heater-divider-rating/headroom-review.html). Next: actual monitor supply, latched/hysteretic fault response, startup/overshoot/reverse paths and exact hot parts, then native adoption and populated fit. No native change; objective6 remains incomplete.

## November26 monitor supply and fault hold (HD-011)

182 evidence checks pass for the finite-current monitor and two-comparator hold study. Corrected feedback removes64.975uA nominal idle LED current; initialized550V regulator-short probe peaks293.631917V and the half-step repeat differs0.360mV. Allocated detector window289.827–297.391V includes added load/leakage; feed-resistor heat bound1.726W each remains a selection/fit requirement.

Startup is model-invalid and aborts;320V coupled reset probe has no transient solution. The successful diagnostic uses an initial test reset, not proposed hardware, and has not reached final clamp equilibrium by3s. No native change or qualified protection. [HTML report](engineering/component-selection/heater-divider-rating/monitor-review.html). Next: supported startup/reset,320V solve, reverse/hot limits and exact carriers, then populated fit. Objective6 remains incomplete.

## November26 positive fault-reset threshold (HD-012)

Candidate1k hold-output resistor changes the allocated reset range from−0.665..65.769V to25.565..86.974V. Three powered-monitor runs complete; nominal reset28.218V and refined28.223V.1,695 source/equation/waveform/native checks pass. The monitor's initial reset is no longer assumed to occur at an offset-sensitive near-zero threshold.

Three startup runs still fail: the isolated comparator model crosses invalid-input logic, while the coupled pass/reference model stops earlier. No hardware startup, native adoption or protection release. [HTML report and low-voltage bench scope](engineering/component-selection/heater-divider-rating/reset-review.html). Next: exact monitor/carriers and low-voltage startup measurements; continue independent connector/socket selection and populated fit. Full-supply monitor-before25.565V ordering remains unproved. Objective6 remains incomplete.

## November26 pot-connector mating geometry (HI-004)

Archived manufacturer drawing visual review resolves the10.16mm mating-side PCB-edge-to-peg limit; nominal mated envelope adds7.65mm beyond the header face. Six library/datum comparisons and four edge controls pass; the ten-pot/thirty-terminal audit is refreshed against current native boards. No board changed and no actual connector placements checked. Current H1 visual/tolerance comparison, cable bends, latch/finger/withdrawal space and populated fit remain open. [HTML report](engineering/whole-amp/harness-integration/mating-review.html) and [Luna journal](docs/design-journal/chapters/harness-mating-datum.html). Next: complete exact mating/cable qualification and consume this envelope in populated placement. Full drill body/bit access and objective6 remain incomplete.

November 26 HI-005: ten pot interfaces now export a straight-exit wire reservation from the candidate mate. The manufacturer’s 12.70 mm relaxed-wire recommendation gives a planning distance of 20.35 mm from header front to nearest restraint; eight boundary and invalid-input controls pass. The source diagram, actual wire, bends, latch and withdrawal remain unqualified; no populated placement is checked. Native boards are unchanged, and drill body/bit measurements remain pending. [HTML review](engineering/whole-amp/harness-integration/wire-dressing-review.html).

November 26 HI-006: 1,050 normalized pot-harness DC cases and seven analytic/rejection controls identify coupling-fault exposure. Twelve paired generic-tube DC solves complete; the C17/RV7 example gives 0.162057 W at fixed B_PRE 267.11 V and 0.289923 W at 355 V. Exact pot DC/track/wiper ratings and actual source bounds remain open; the 0.25 W comparison is not a qualified RV7 limit. Native circuit and boards are unchanged. No insulation, populated-fit or fabrication release. [HTML review](engineering/whole-amp/harness-integration/pot-voltage-review.html).

November 26 HI-007: the exact proposed B25K-3LA listing gives 0.25 W, while an older differently identified distributor sheet gives 0.5 W for linear pots. The current manufacturer family PDF does not resolve exact DC, temperature-dependent, partial-track or wiper limits. Retain the evidence conflict; no higher rating, replacement or native change adopted. [Source review](engineering/whole-amp/harness-integration/evidence/pot-rating-source-review.html).

November 26 equipment guide (FB-167): exported test hardware, instrument capabilities, staged requirements, measurement equations and vocabulary to a self-contained HTML file. Isolated-copy offline checks pass at desktop/mobile widths with ten rendered equations and no asset requests or layout errors. Exact models, China sourcing and physical test procedures remain open; no hardware test or fabrication approval. [Guide](docs/engineering-reader/test-equipment.html); [portable export](docs/engineering-reader/exports/test-equipment.html).

November 26 HI-008 / CU-001: JR4 connector candidate has zero native DRC violations and zero opens after widening complete WET_TOP/WET_W nets and the new ground branch to 0.6 mm. The candidate now records 35 µm nominal outer copper; minimum finished foil30 µm and barrel20 µm require fabricator acceptance. Existing wet segments change width only; unrelated copper and original rules are preserved, with an added wet-net width rule. Conditional0.25 mA/70°C/20%-narrowing calculations give16.24/16.02 µV track-plus-via drops; pad/harness loss, thermal rise and faults remain unqualified. All four active boards lack explicit stackups and still need per-path current qualification. Mated wire exit extends7.07 mm and first restraint19.77 mm past the board; no active native adoption, populated fit or manufacturing release. [Placement](engineering/whole-amp/harness-integration/reverb-placement-review.html); [copper review](engineering/whole-amp/pcb-measured-r/current-budget/copper-review.html). Objective6 remains incomplete.

November 26 CU-002: widened all79 straight supply segments and four arcs in the Reverb connector candidate to0.8 mm. Recomputed12 conditional load cases against current passive values and complete OPA2134 pin maps;100 mA covers the retained diagnostic envelope. At30 µm minimum finished copper,20% narrowing and70°C, rail track-plus-via drops are26.770/32.328 mV and finished-width margins are1.885/1.555 against the50 mV allocation. Native DRC0/opens0;15 supply checks and4 negative controls pass. The first generator missed four arcs; both checks rejected it before correction. No active-board adoption, thermal/fault qualification or populated fit. [Report](engineering/whole-amp/pcb-measured-r/current-budget/supply-copper-review.html). Next: shared return/driver paths, protected transients and finished-spacing review; objective6 remains incomplete.

## November26 broader reverb candidate copper (CU-003 / FB-170)

Twelve additional candidate nets now use 0.8mm relay/driver, 0.6mm driven audio and mostly1.0mm ground copper. Eight local ground sections use0.6/0.8mm; two original0.3mm sections beside C607 WET_AC remain unchanged pending high-voltage clearance review. Ten explicit relay-area segment changes and one diagonal remove the17-finding uniform-width trial without waivers. Fresh HI-00837checks/4controls and nativeDRC0/opens0 pass; three disposable corruption trials are rejected, including an undeclared endpoint that DRC alone accepts.

CU-00318checks/3controls confirm output-node identities and lower summed track resistance under identical assumed30µm finished foil/20% width tolerance/70°C construction. This is not shared-return, thermal, protected-current or insulation qualification. CU-001/002 conditional load/drop checks are refreshed. Active source CAD, blocks, mounts and mechanical reserve remain unchanged; native adoption and full populated three-board/drill fit remain open. [HTML review](engineering/whole-amp/harness-integration/reverb-placement-review.html). Objective6 remains active. Next: sensitive-node loading and high-voltage interface spacing, then native integration and populated fit.


## November 26 — wider C607 return and voltage screen (VS-002)

The HI-008 candidate moves the C607-adjacent ground outward and widens two sections from 0.3 to 0.6 mm; nominal pad gap increases 0.40 to 0.85 mm. Ordinary DRC remains zero with zero opens. The conditional voltage screen removes two wet-clearance findings but retains 47 dry-path reports across 45 typed pairs. The prior-copper comparison has 51 reports because it also includes two violations of the new 0.6 mm ground floor. 1,024 DC cases and 16 evidence checks pass; no insulation or native-adoption approval. [HTML report](engineering/whole-amp/reverb-600/voltage-spacing/domain-review.html). Next: resolve buffered tube-interface fault bounds, select exact rated connectors and reroute the dry corridor before populated chassis fit. Objective 6 remains incomplete.


## November 26 — composite effects-return feasibility (CB-002)

18 standalone cases and seven transients complete. A low-voltage error amplifier with a high-voltage gain/follower stage and modeled servo current sink gives134.975V peak/0.0674%THD at1kHz. Full-swing20kHz gives131.389V/1.1504%THD and fails the1% screen. Three sensitivity operating points are invalid; no component acceptance follows.75 independent checks and three corrupted-record controls pass. A necessary2mA sink bound permits only115.546pF at135V peak/20kHz/340kΩ; the follower thermal estimate is123.73°C at assumed70°C ambient, leaving inadequate qualification margin. [Report](engineering/whole-amp/effects-loop/common-buffer/composite-review.html). Next: supported transistor/init behavior, gate protection, current/thermal package and actual references, then integrated-loop/voltage-domain routing and populated chassis. No active CAD change; objective6 remains incomplete.


November26 FB-173: clarified minimum finished copper and 50% width margin in the existing [supply copper report](engineering/whole-amp/pcb-measured-r/current-budget/supply-copper-review.html#minimum-copper-margin). The example distinguishes manufacturing narrowing from engineering margin and width from current capacity; branch/shared-return, pulse/fault and local restriction checks remain required. No native CAD change or all-board thermal/fabrication approval.


## November26 composite operating-point recovery (CB-003)

20 runs retain three original invalid DC points and recover all ten guided closed/loop fixtures using released internal guesses; paired voltages agree within1mV.69 independent checks and3 corruption controls pass; maximum accepted KCL residual2.832nA. Low-threshold4.7pF compensation has28.830deg phase margin and fails45deg target;10pF strong/weak authored corners give46.204/126.094deg. This resolves numerical initialization for the selected cases, not physical startup or production corners. CB-002 full-swing distortion/thermal issues remain; no native change or release. [HTML report](engineering/whole-amp/effects-loop/common-buffer/composite-review.html#operating-point-recovery). Next: actual output/sink device, gate protection and heat/current path before integrated-loop routing and populated fit. Objective6 remains active.


November27 FB-175: reinforced aircraft-mechanic English in the writing standard, journal contract and chapter template. Revised the current composite-return chapter for direct wording and defined terms. Untouched historical chapters are not claimed reviewed. Electrical results and native files are unchanged by the writing edit.


November27 CB-004 / FB-176–178: twelve ideal load/bias cases pass44 arithmetic checks. The500pF overload case needs8.4916mA load-only peak;13mA trial bias produces5.2W standing heat. No device, hot continuous operation or populated heat path is qualified. [Calculation](engineering/whole-amp/effects-loop/common-buffer/composite-review.html#output-current-heat). Drill tip-to-rear210 mm and bit projection28 mm are recorded; FB-178 resolves widest chuck to46.5 mm and supplies motor housing width51 mm. Housing height/axis offset, chuck length, actual fastener positions and swept access remain open. No native CAD change; objective6 remains incomplete.


November27 FIT-012 / FB-179–180: current native board screw access checked against31 known package bounds;231 packages remain unknown. The28 mm exposed bit flags Power H1/C26 and H2/C25 under the proposed2 mm handling allowance. A44 mm exposed trial and optional precision driver clear this known subset only.381 CAD checks pass, including agreement on both flags and35-solid STEP roundtrip. [Report](engineering/whole-amp/mechanical/review/bench-tool-access.html). Native boards unchanged. Right-angle driver is an unselected option. Next: final three-board package/support layout and complete fastener approaches. Objective6 remains incomplete.

November27 FB-181: user-supplied KD Industrial storefront verified as current Shenzhen Hanlongjia Technology listing. Custom sizes/OEM are advertised; no one-piece quote or stock fit established. [Supplier comparison](engineering/whole-amp/mechanical/review/chassis-supplier-kd.html). No contact, upload or order.

**7 December · FB-261.** Mable supplied construction and winding specifications. The 345 Ω full-primary and 0.5 Ω low-winding resistances match existing nominal model inputs; 172.5 Ω per half remains an assumption. Test definitions for inductance, leakage, capacitance and 50 mA DC remain incomplete. No quote, 20 Hz record or physical qualification. [Supplier record](engineering/component-selection/current-build/mable-supplier-2026-12-07.json).
