---
id: VAL-085
type: validation
domain: cross-domain
status: documented
updated: 2026-12-26
---
# Electrical corrections and board restart

## Scope
FB-383 and FB-384. Continue the [two return filter cases](../../engineering/whole-amp/revision-b/winding-gain.html#filter) and [220 V winding protection](../../engineering/whole-amp/revision-b/surge.html#resolution). FB-384 supersedes only the layout hold in FB-383. Start all required electric boards from current sources. Keep the earlier board drafts intact. Assume the output transformer works for design only. The separate effects return and high voltage supply winding still require analysis.

**FB-386 and FB-387 · December 26, 2026.** Use multilayer boards where useful. Check board current paths with [LoopViz](https://github.com/marqueztronics/loopviz) where compatible. Keep the actual current, voltage drop and heating checks separate.

**FB-389 · December 26, 2026.** Use local LoopViz current maps. Calculate copper loss under the stated load. Keep temperature and cooling checks open.

**FB-390 · Zero-ohm links.** Compare 0 Ω links with short jumpers or an extra layer pair. This is an option for a local crossing. Keep the return paths and spacing requirements.

**FB-391 · Skip the short.** Exclude the follow-up video. Keep zero-ohm links as an idea only. The layer count remains open.

## Heat flow across all circuits

FB-392 extends the copper loss check to every circuit. Track part losses, heat sinks, both decks, Reverb, and external heat sources. Show missing inputs and the effect of airflow assumptions. Separate calculated loss, temperature estimates, and bench evidence.

## Evidence
Start with [the prior electrical revision](VAL-084-revision-b.md). Preserve its measured and simulated results separately.

## First routed set
December 26, 2026. All three filled B1 boards passed a KiCad 10 design rule check with schematic parity. The initial set used six layers for Main and Power and Control. Reverb used four. The PCB check included 444 footprints and 803 required connections. Keep revisions after this checkpoint distinct.

The [current viewer](../../engineering/whole-amp/revision-b-layout/heat.html) shows current and power per area. A reduced-copper comparison of 61 nets identified four that exceeded the assigned copper resistance. Rework +12V, +5V, PRE_HEAT_A and U5_DAMP. No hardware claim.

The [pre-command check](../../engineering/whole-amp/revision-b/commission/inhibit.py) screens saved traces only. Keep the 275 mA slow and 450 mA fast thresholds. At 800 ms between starts, the high comparison stayed below the slow limit at 220 V. The 132 V and 242 V cases still crossed.

## Rear recess and contacts

The [recessed eight-layer trial](../../engineering/whole-amp/revision-b-layout/evidence/recess-trial.json) retained the earlier backplate. Center the 121.4 mm recess. Keep the 15 mm depth. The first outlines overlapped the metal. Move J1108 between the two heater groups. Trim both horizontal boards. The plate step does not establish installed height.

The first four resistance misses cleared after adding local +5 V and +12 V copper and changing the heater and damping paths. Check the resulting [board parts](../../engineering/whole-amp/revision-b-layout/evidence/b1-positions.csv) and [connector map](../../engineering/whole-amp/revision-b-layout/evidence/b1-plugs.json) before applying any older part study. Never order both sets. The B1 parts include 429 components and headers, 14 mounting holes and NT630 made of copper.

The [regulator study](../../engineering/whole-amp/revision-b-layout/evidence/regulator-heat.json) found six thermal failures with U6 on the U4 sink and 0.25 K/W of extra resistance. Keep U4 separate. Restore the U5, U6 and U7 group. The new jack return uses a separate pickup sense path to JR3.2. Retain the unknown case and cable connections as a separate test.

## Circuit heat checkpoint

The saved B1 projects have 260 named electrical nets. The [initial reduced-copper screen](../../engineering/whole-amp/revision-b-layout/evidence/initial-paths.json) had four resistance misses. The new layout cleared all 61 assigned budgets. The other 199 routes have pair sensitivity maps only. Compare the actual load before assigning heat. The Reverb sense lead now reaches JR3.2. All 21 [return checks](../../engineering/whole-amp/revision-b-layout/evidence/reverb-transfer.json) are below 1 mΩ. The calculation excludes contact noise.

For FB-392 use the [layer extraction](../../engineering/whole-amp/revision-b-layout/evidence/thermal-stack.json) and [thermal model checks](../../engineering/whole-amp/revision-b-layout/evidence/thermal-check.json). Check foil area, heat balance and solver limits. Use the [fit trial](../../engineering/whole-amp/revision-b-layout/evidence/fit.json) for the new tab axes. Hold J1109 pending a credible mating path and dimensions. Keep all current, timing, spacing, temperature and winding qualifications open.

## Reader and heat sources

Open the [B1 board viewer](../../engineering/whole-amp/revision-b-layout/index.html). It uses the native survey and the saved filled copper. Search by part or net. Select a pin to inspect the route and the source of its resistance. The current shown is a path test. A monitor tap can give a long path but carry little current. The operating heat study uses separate charging paths at C29 and C30 and split loads where the current is known.

Keep [the heat inputs](../../engineering/whole-amp/revision-b-layout/heat/CONTEXT.md) separate from heat sink ratings and from recorded temperatures. Use the [U5 energy comparison](../../docs/design-journal/calculations/current-power-packaging.html#b1-feed-heat) to distinguish pulse energy and a stuck branch.

## Effects loop test coordination · FB-415

The owner is testing the effects loop during the board review. Use reported readings and retain corrections in the [event ledger](../feedback/events.json). Carry the terminal pairs, fixture, instrument range and readings into each comparison. Record a missing condition as open. Keep the small signal calculation, overload model, loose transformer tests and complete amplifier measurements separate. Do not infer a passing test from activity alone. The output transformer assumption does not apply to the effects return transformer.

## Effects loop updates and B1 plugs

Use the [owner readings](../../engineering/whole-amp/revision-b/loose.html#reported) for FB-415 through FB-425. The load measured 49.7 kΩ. The C4 and C5 indications were 2.59 nF. Preserve the 0.01 nF empty reading separately. The data sheet example does not resolve the capacitor tolerance or the winding order. The [model comparison](../../engineering/whole-amp/revision-b/evidence/loose-loaded-comparison.json) contains 72 separate model cases with a matched analytical calculation. Keep the [fixed-resistance alternatives](../../engineering/whole-amp/revision-b/filter-pairs.html) separate from the warm winding study.

Use the [parts and pin finder](../../engineering/whole-amp/revision-b-layout/parts.html) for 429 board parts, 57 plugs and 78 crimp terminals. Retain all 20 empty positions. The 146 same-family pairs require physical key and cable checks. Of the 185 identities, 151 have China catalog links and 34 require domestic confirmation. The international part codes are search hints only.

Read the [tray screen](../../engineering/whole-amp/revision-b-layout/fit.html) before accepting J1109. Keep the [R22 copper study](../../docs/design-journal/calculations/current-power-packaging.html#b1-r22) separate from the saved board. The wide surface patches failed four creepage checks. The smaller patches passed the geometry screen. Check the separate [winding protection](../../engineering/whole-amp/revision-b/repeat-check.html) before treating any operating case as a hardware limit.

## Heat transfer and winding drift

For FB-392, use the [thermal calculation and two-position check](../../engineering/whole-amp/revision-b-layout/thermal-method.html#transfer). The solver applied power at 430 source positions and recorded 184,900 mean pad responses. It reversed the thermal node pairs, using the junction for U4 through U7. The largest reciprocity error was 1.01 × 10⁻⁷ K/W or less. This is a mathematical check of the fixed cooling assumption. It gives no measured temperature or release.

For FB-415, use the [winding temperature trial](../../engineering/whole-amp/revision-b/filter-hot.html). With a 1,000 pF winding example and 0.6 Ω on the low side, the 1,639 pF and 863 pF timing pair failed the upper limit. Increasing the first value by 12 pF left only 54.47 mV of upper margin in the refined trial. Keep R909 and RV901 unchanged. Separate loose transformer readings and probe validation from the overload model. No remote instrument changes belong to the thermal calculation.

## Heat flow at each B1 board

Use the [board maps](../../engineering/whole-amp/revision-b-layout/flow.html) and [calculation notes](../../engineering/whole-amp/revision-b-layout/thermal-method.html). FB-392 covers Main, Power and Control, and Reverb. The solver applies the combined currents to the foil and barrel paths. It keeps a probe with no known operating current out of the total. At 0.075 mm, the selected return on Main measures 1.82854 mΩ in the model. The Power and Control return gives 1.85161 mΩ. Retain the checked-in B1 layout as the reference geometry. The R22 trial copper is a change under test.

At 70 °C air and 220 V, with a light auxiliary load, the estimated R22 pad is 104.6 °C in the axial lead test at 1 mm. Both outer faces together lower it to 80.7 °C in a trial. Adding the inner area lowers it to 79.7 °C. Check grid dependence and the installed lead, airflow and insulation conditions. The 132 V high load on the 120 V connection raises U4 to 93.95 °C. The restricted cooling trial gives 99.15 °C. The static 97 °C target is internal. It provides no hardware rating.

Keep the output transformer assumption separate from the owner's effects return tests. The wet level model also has a small signal discrepancy near 3.75 V. Do not use the thermal trial to change the original calibration or its acceptance threshold.

## B1 heat decisions and transformer boundary

Read the [main heat findings](../../engineering/whole-amp/revision-b-layout/findings.html), [device comparison](../../engineering/whole-amp/revision-b-layout/devices.html) and [supplemental losses](../../engineering/whole-amp/revision-b-layout/loss-tests.html). Use the two surface areas per resistor as the preferred Main trial. Rebuild it with [cooling_trial.py](../../engineering/whole-amp/revision-b-layout/native/cooling_trial.py). The temporary board matched the tested geometry. This keeps one active B1 project per board. Preserve the earlier failed creepage trial. Maintain the regulator heat sink targets and positive interruption. Keep the Reverb control away from the hot air path. Reference air, board, body and junction temperatures are separate.

At the effects transformer, keep the later raw readings and the low-winding lead subtraction. Compare the [warm transformer cases](../../engineering/whole-amp/revision-b/filter-hot.html). The 1 kΩ trimmer trial lacks full adjustment travel with a single 7.50 kΩ resistor. Keep the actual B1 values. The two reworked filter pairs remain model-dependent. Leave the winding protection and the physical effects transformer checks open.

## Drive resistor test

Compare the [Drive trial](../../engineering/whole-amp/revision-b-layout/evidence/split-target-1-325-drive-64.json) with the [single R22 case](../../engineering/whole-amp/revision-b-layout/evidence/thermal-target_leads-1-325-drive-64.json). Both use the same electrical load at 220 V. Model the leads. Keep all board rules on. R145 and the copper changes are still trials. Keep the [K3 series clamp](../../engineering/whole-amp/revision-b/k3-pair.html) separate.

## Paired loads and wet control

Read the [Main comparison](../../engineering/whole-amp/revision-b-layout/drive-heat.html), [EL34 report](../../engineering/whole-amp/revision-b-layout/screens/index.html) and [wet control evidence](../../engineering/whole-amp/revision-b-layout/wet-settled.html). The [independent replay](../../engineering/whole-amp/revision-b-layout/evidence/drive-pairs-check.json) reproduced the paired resistor and C141 trial with no open connections or KiCad violations. The new holes, four copper areas and C141 move are one alternative. The patch starts at saved B1. Do not stack it with earlier patches. Read the 199.41 °C body sensitivity alongside the 99.70 °C Main peak. Neither is measured. Compare lead metal, air, tube radiation and capacitor heating before down-selection.

FB-436 permits up to 30 concurrent agents. Split work by ownership. Use the host capacity available. Keep the owner's bench activity independent. Resume interrupted simulation jobs from private inputs with a matching circuit hash. A machine restart does not count as validation.
## Output wiring and EL34 fault coverage

Use the [heater calculation](../../engineering/whole-amp/revision-b-layout/heater-heat.html), [heater profiles](../../engineering/whole-amp/revision-b-layout/evidence/heater-profiles.json), [wire cases](../../engineering/whole-amp/revision-b-layout/evidence/heater-wire.json) and [screen fault comparison](../../engineering/whole-amp/revision-b-layout/screens/pin4.html). At the 198 V lower corner, 20 mΩ leaves only 17.96 mV above the entry limit. The separate 8 V midpoint stress uses eight external parts. Keep both bypass failures open. The common screen monitor and the two cathode shunts cannot distinguish every individual screen fault. Do not infer protection from the common reading.

Keep T05 active while developing T14 under FB-384. The archived board hold remains valid on the earlier three drafts. The new B1 boards are still on manufacturing hold.
## T05 load and connector transfer

Use the [choke sensitivity](../../engineering/whole-amp/revision-b/filter-loss.html), [cycle records](../../engineering/whole-amp/revision-b/evidence/choke-check.json), [supply study](../../engineering/whole-amp/revision-b-layout/u6/index.html), [direct bank runs](../../engineering/whole-amp/revision-b-layout/evidence/carrier-supply.json) and [connector trial](../../engineering/whole-amp/revision-b-layout/mating/index.html). The 1,000 pF trial with 0.7 Ω low winding missed the low limit by 0.264 V at 85.888 mΩ per choke. The upper case missed by 0.087 V at 60.4 mΩ. No extra 15 V current was awarded. Eight previously limiting supply inputs passed the 16 V check under each direct load. The highest increment left 13.38 mV. The four-regulator model and the board response are separate. Use the mating trial only with its own [copper record](../../engineering/whole-amp/revision-b-layout/mating/evidence/thermal-inputs.json). No owner effects test was used as a powered return result.
## Power copper and opening reserve

Compare the [rectifier lead paths and maps](../../engineering/whole-amp/revision-b-layout/plug-heat.html), [Power spacing](../../engineering/whole-amp/revision-b-layout/spread/index.html), [108 heat balances](../../engineering/whole-amp/revision-b-layout/evidence/plug-study.json) and [cooling study](../../engineering/whole-amp/revision-b-layout/cooling/index.html). The plug trial makes D5 hotter. The wider copper removes that rise on the target grids. Restricted air leaves the capacitor pads hot. No insulation, cooling or component qualification follows. Check the [return choke data](../../engineering/whole-amp/revision-b/return-parts/index.html) before selecting a different coil.

Keep the [gain trials](../../engineering/whole-amp/revision-b/evidence/shunt-window.json) with the [China source check](../../engineering/whole-amp/revision-b/shunt-parts/index.html). At 132 V and 4,000 ms between starts the calibrated candidate has 1.039 mA opening reserve. The separate initial and solder allowances reduce that to 0.514 mA. The corresponding forward limits do not change the inverse ADC reader. Check the direct replays at [220 V](../../engineering/whole-amp/revision-b/evidence/shunt-direct-220-512.json) and [242 V](../../engineering/whole-amp/revision-b/evidence/shunt-direct-242-128.json). The board and trips remain unchanged.
## Ground and winding recovery

Use the [ground cut study](../../engineering/whole-amp/revision-b-layout/clearance/index.html#return) with the [target](../../engineering/whole-amp/revision-b-layout/evidence/relief-target-0.5-453-drive-64.json) and [restricted](../../engineering/whole-amp/revision-b-layout/evidence/relief-shielded-0.5-453-drive-64.json) 242 V Drive cases. The inspected return rises from 3.782915 to 4.021505 mΩ. Local projected capacitance on HV_A also rises. The highest board pad stays at C30. Read [the regulator comparison](../../engineering/whole-amp/revision-b-layout/cooling/full.html) for board and tab assumptions. The [screen calculation](../../engineering/whole-amp/revision-b-layout/screens/drive.html#timing) separates short pulses from sliding means.

Use the [winding viewer](../../engineering/whole-amp/revision-b/winding-heat.html) and the [242 V direct calculation](../../engineering/whole-amp/revision-b/evidence/shunt-direct-242-256.json). With both extra RESI allowances, 400 ms spacing gives 268.804 mA before event two and 277.691 mA afterward at 242 V. Preserve the independent path. Use [T05 ripple](../../engineering/whole-amp/revision-b/return-ripple/index.html) as a separate fixed-duty sensitivity.
## Editable Power review candidate

Open [the Power review project](../../engineering/whole-amp/revision-b-layout/power-review/power/PowerControl_B.kicad_pro). Compare the [final receipt](../../engineering/whole-amp/revision-b-layout/evidence/power-review.json) with [the verified clearance geometry](../../engineering/whole-amp/revision-b-layout/clearance/evidence/checks.json). The candidate replaces only the Power board, rectifier sheet and one footprint relative to the control set. Keep all originals. The alternate 20.32 mm lead span and plug path still need physical checks. Use the [can part report](../../engineering/whole-amp/revision-b-layout/can-parts/index.html) and require a vent path above each can. Keep the 7 mm bias capacitor lead forms separate from the actual part pitch.
## Editable Main review candidate

Open [Main](../../engineering/whole-amp/revision-b-layout/main-review/main/Main_B.kicad_pro). Use the [verification receipt](../../engineering/whole-amp/revision-b-layout/evidence/main-review.json). The saved pair patch precedes the vent patch. The new layout moves C10, R16 and C14 and clears two openings. Use the [centered trial](../../engineering/whole-amp/revision-b-layout/fit/vent/centered.html) and [seal check](../../engineering/whole-amp/revision-b-layout/seal/index.html). The 0.50 mm stress case misses copper by 0.154036 mm and the C14 box by 0.19374 mm. Keep the geometry and the [case heat](../../engineering/whole-amp/revision-b-layout/can-heat.html) conditional. The actual assembly, gas path, temperatures and safety remain open.
## Wider Main and current transfer

Open the [wider candidate](../../engineering/whole-amp/revision-b-layout/wide-review/main/Main_B.kicad_pro). Check the [KiCad receipt](../../engineering/whole-amp/revision-b-layout/evidence/wide-review.json). The first widening attempt produced [three short markers](../../engineering/whole-amp/revision-b-layout/evidence/main-wide-rejected.json). The revised tracks clear the [0.50 mm shift](../../engineering/whole-amp/revision-b-layout/fit/vent/centered.html#wide). Leave both openings at Ø4 mm in this trial. Check relay pickup on the physical assembly. Use the matched [current maps](../../engineering/whole-amp/revision-b-layout/vent-current/index.html) and keep the rejected route out of the project. The 6.5 µH return stays a trial.
## Matched board heat and load correction

Check the [three layouts together](../../engineering/whole-amp/revision-b-layout/review-heat.html). Match the five loads on two grids under both cooling conditions. Include the four thin and four close comparisons. The 0.5 mm restricted 132 V Drive case puts the U4, U6 and U7 junctions at 99.19, 97.94 and 98.72 °C. Keep the 97 °C project limit. Read the [supply experiment](../../engineering/whole-amp/revision-b-layout/cooling/full.html) separately. The [reverb sweep](../../engineering/whole-amp/revision-b-layout/wet-band.html) still needs a physical settling check.

Use [waveform power](../../engineering/whole-amp/revision-b-layout/screens/rails.html#load) to size the speaker load. Compare [36 sharing cases](../../engineering/whole-amp/revision-b-layout/load-bank.html). The 54-part bank remains a proposal. Keep the 26 W fixtures separate. Check the [U7 change](../../engineering/whole-amp/revision-b/china.html#u7) against the current buyer guide. Keep its former ST sample on hold.
## Drive leads and T05 current allowance

Compare [the five lead models](../../engineering/whole-amp/revision-b-layout/lead-heat.html) at 135 choices each. Ten full solutions agree within 0.00000004 K. This verifies the calculation under the stated assumptions. It leaves the actual lead material, mount and heat limits open. Check [the proposed off-board load parts](../../engineering/whole-amp/revision-b-layout/load-parts/index.html) separately.

Keep the [6.5 µH tone selections](../../engineering/whole-amp/revision-b/choke-fit.html#audio) distinct. Twelve load assumptions give 648 branch estimates from 54 tone results. The [10 µH bridge comparisons](../../engineering/whole-amp/revision-b/filter-loss.html#all-legs) include five low and four high results. Keep T05 and the U6 change open.
## Part currents and filter pairs

Use the [reader](../../engineering/whole-amp/revision-b-layout/review-heat.html#inputs). Its first 14 load cases match 6,048 part locations across those cases. The solver balances 64 thermal networks to within 0.000000006 W. Both grids put U4, U6 and U7 beyond 97 °C with restricted cooling on all four 132 V expansion cases. Read the 100 ms windows at 1.1 to 1.2 s for quiet and 0.8 to 0.9 s for the other inputs. Keep the two speaker power measures separate.

Test [the four filter values](../../engineering/whole-amp/revision-b/match.html#select) on both legs independently. Use the actual original LC values when removing the prior filter. Correcting the 500 pF comparison gave agreement with the circuit solver at all 180 points. Confirm 3,888 calculator voltages, the invalid input controls and the signed margin. The audio and carrier estimates still need full-level and hardware checks.
## Earlier meter readings and crossed parts

Use [the 144 solves](../../engineering/whole-amp/revision-b/winding-data.html) for the 164 and 166 Ω readings with a 0.5 Ω assumption. The 36 finer runs kept all 12 misses. At 20 kHz, 10 cases missed low and two missed high. The largest calculated combined winding loss was 370.301 mW. Inspect [the derivation](../../docs/design-journal/calculations/pa-feed-negative-budget.html#t05-dcr). Keep the later readings separate. Use the [carrier comparison](../../engineering/whole-amp/revision-b/carrier-match/index.html) with the [X2 calculation](../../docs/design-journal/calculations/current-power-packaging.html#t05-x2). Do not count carrier harmonics as full-level circuit tests.
## Layer, load and duration decisions

Check [the circuit comparison](../../engineering/whole-amp/revision-b-layout/review-heat.html#sheet-study) against the 24 matched inputs and 104 solutions. Each of 50 sections appears once per load and cooling case. Assign R145 to R22 and R146 to R21 on Main 06. Keep 53 unknowns blank, the return junction in copper and off-board loads separate. In the [35 mA comparison](../../engineering/whole-amp/revision-b-layout/cooling/step35.html), the 464 conditions use 336 different circuits. Restricted cooling misses 48 times at 132 V. Heating through the tabs alone and through the parallel lead path gives different U6 values at the same electrical input. Keep the original allowance.

Inspect [the 0 Ω comparison](../../engineering/whole-amp/revision-b-layout/crossings/index.html) and [its calculations](../../docs/design-journal/calculations/current-power-packaging.html#b1-crossings). Keep 6, 8 and 4 layers. The chosen cut trials broke 56, 61 and 54 connections. The one-via channel switch alternative changed model timing by no more than 5.83 ns. The [T05 duration comparison](../../engineering/whole-amp/revision-b/winding-data.html#time) retains the cycle 18 result and checks it against later cycles. No installed result.
## Extended return and pulse decisions

Compare [the 360-cycle result](../../engineering/whole-amp/revision-b/evidence/tone-hold-choke-2-1200-360.json) with [the 18-cycle table](../../engineering/whole-amp/revision-b/choke-fit.html). The first high crossing occurs at cycle 237. Each solver step spans at most 1/1,200 of a cycle. Treat [the capacitor options](../../engineering/whole-amp/revision-b/filter-cap-parts/index.html) as sourcing leads. Keep [the power tray trial](../../engineering/whole-amp/revision-b-layout/sink-parts/passive.html) separate from the [catalog comparison](../../engineering/whole-amp/revision-b-layout/sink-parts/index.html). The rear contact change can undo the recovery.

Preserve the opening, fast and slow limits. The 220 V, 800 ms [calculated repeat](../../engineering/whole-amp/revision-b/evidence/opening-train-220-800-256.json) exceeds the 264 mA opening at the third event with the calibrated shunt. Read [the derivation](../../docs/design-journal/calculations/current-power-packaging.html#pulse-train). Keep the opening check even if a delay is used. The model replays sampled current and cannot prove a hardware restart.
## Return carrier and actual capacitor placement

Review [T05-A native checks](../../engineering/whole-amp/return-carrier/evidence/native.json), [the 13 issued files](../../engineering/whole-amp/return-carrier/evidence/seal.json) and [the local pad model](../../engineering/whole-amp/return-carrier/pad-heat/index.html). The direct model gives 41 early passes in 48 distinct cases. See [the paired locations](../../engineering/whole-amp/revision-b/match.html#direct-placement). Retain [the winding misses](../../engineering/whole-amp/revision-b/winding-data.html#time) and [the three-board guard](../../engineering/whole-amp/return-carrier/evidence/protected.json). Keep the carrier separate from the three B1 amplifier boards. The high winding, bridge bias, temperature and hardware acceptance remain open.
## T05 held levels and copper paths

Read the [36 ms test](../../engineering/whole-amp/revision-b/held-level.html), [installed grades](../../engineering/whole-amp/revision-b/return-duration/index.html#final), [pad heat](../../engineering/whole-amp/return-carrier/pad-heat/foil.html) and [three-terminal current paths](../../engineering/whole-amp/return-carrier/evidence/junctions.json). Keep the former 784.5 pF averaged test separate from the 784.0 pF fitted calculation. Bench, connection and release remain open.
## T05-B and repeated winding events

Check the [native file receipt](../../engineering/whole-amp/return-carrier/revision-b/evidence/seal.json), [original copper](../../engineering/whole-amp/return-carrier/index.html), [heat allocation](../../engineering/whole-amp/return-carrier/heat-inputs/index.html), [control failures](../../engineering/whole-amp/revision-b/control-loss/index.html) and [replay histories](../../engineering/whole-amp/revision-b/repeat-limit.html). The 4 s trial stays a calculation. Keep the installed protection unchanged.
## Short drive and unequal lead cooling

Check the [T05-B drawing viewer](../../engineering/whole-amp/return-carrier/candidate.html), [short switching readings](../../engineering/whole-amp/revision-b/driven.html) and [reservoir cases](../../engineering/whole-amp/revision-b-layout/reservoir-heat.html). The latter covers 96 pad models and 77,760 pairs with separate lead paths. Keep the 15,552 matched-lead cases separate. These are simulated temperatures.
## Carrier thermal viewer and reservoir fit

Inspect the [612 board heat calculations](../../engineering/whole-amp/return-carrier/heat.html#study), [T05-B planes](../../engineering/whole-amp/return-carrier/revision-b/analysis/CONTEXT.md), [control power comparison](../../engineering/whole-amp/revision-b/control-margin/index.html) and [two can reservations](../../engineering/whole-amp/revision-b-layout/can-room/index.html). Four layers and three gaps were displayed for each of 52 selections at two screen widths. Keep the stand-alone return unpowered.
## T05-C land measurements

Compare the [measured land drawings](../../engineering/whole-amp/return-carrier/pads.html) with the [seal](../../engineering/whole-amp/return-carrier/revision-c/evidence/seal.json). All 24 plotted features match. The second ERC and DRC run found no errors, opens or schematic differences. Use [the B thermal results](../../engineering/whole-amp/return-carrier/heat-b.html#detail) only for B. Keep [China resistor evidence](../../engineering/whole-amp/revision-b/control-ratings/index.html) distinct from lot acceptance. Read [the alternative Power diode leads](../../engineering/whole-amp/revision-b-layout/can-offset/index.html) before evaluating common faults.
## Matched return board and rail heat

Check the [1,328 B and C board pairs](../../engineering/whole-amp/return-carrier/heat-c.html#matched). The 80 C maps have seven views each. Both widths displayed all 560 views and all 57 part names. The [rail cases](../../engineering/whole-amp/return-carrier/rail-heat.html) distinguish a 33 Ω contact from an ideal contact at fixed or increased input. The [original frozen assembly reader](../../engineering/whole-amp/revision-b/fixed-audio.html) covered 1,944 control settings per width. Each setting gave three responses. Preserve the separate direct pulse evidence and acceptance holds.
## Independent C30 board and clamp option

Compare the [two strings](../../engineering/whole-amp/revision-b-layout/can-redundancy/index.html) and [selected whole path](../../engineering/whole-amp/revision-b-layout/discharge.html). The 0.40 mm route exceeded 200 mΩ in the reduced finish. The replacement reached 162.476 mΩ on a 75 µm grid and 161.721 mΩ on a 60 µm grid. Verify [all 67 files](../../engineering/whole-amp/revision-b-layout/can-performance/evidence/project.json). Only the board changed. Check the 22 terminal cases separately from the 47 track cases. Review the [T05 clamp limits](../../engineering/whole-amp/revision-b/control-recovery/index.html) before any board proposal. The 12 µA case misses the SDZ high level. No hardware credit.
## T05-C field and terminal checks

Check the [25 capacitance models](../../engineering/whole-amp/return-carrier/timing/evidence/fields.json), [candidate totals](../../engineering/whole-amp/return-carrier/timing/evidence/centers.json) and [four initial cases](../../engineering/whole-amp/return-carrier/timing/evidence/initial.json). Preserve the 20 kHz low failures. The common trial is the same physical setting at both limits. Keep the [10 ns missing samples](../../engineering/whole-amp/revision-b/evidence/held-missing.json) separate from electrical misses. Compare [the lower-resistance control](../../engineering/whole-amp/revision-b/control-bounds/index.html) against the sealed board. Do not assume an advance shutdown signal exists.
## Fixed banks under pulse drive

Check the [matched reference and pulse runs](../../engineering/whole-amp/return-carrier/timing/evidence/pulse-fixed.json). The 376 kHz and 424 kHz conditions use the same nominal physical banks. Read all five cycles. Do not transfer the [162 earlier averaged passes](../../engineering/whole-amp/revision-b/fit-set/evidence/response.json) to a different board or a long tone. Check the [107 layout heat comparisons](../../engineering/whole-amp/revision-b-layout/can-performance/evidence/heat.json) against the current Power and Control board. The [switch study](../../engineering/whole-amp/revision-b/control-switch/index.html) does not change a sealed board.
## T05-D pads and independent can cooling

Check the [native seal](../../engineering/whole-amp/return-carrier/revision-d/evidence/seal.json) and [T05-C changed bank trial](../../engineering/whole-amp/return-carrier/timing/evidence/pulse-drawn.json) separately. Read both [matched leads](../../engineering/whole-amp/revision-b-layout/can-performance/evidence/case-runs.json) and [independent leads](../../engineering/whole-amp/revision-b-layout/can-performance/evidence/case-paths.json). Count the two leakage assumptions when comparing independent leads. The by-path summary alone shows the fixed-current assumption. Keep the cooling hold.
## MID_RAW stored charge

Read [the D pin map](../../engineering/whole-amp/return-carrier/revision-d/evidence/intent.json). Match R1.2, R2.1 and C2.1 to U1.5. Compare [TI section 6.1](https://www.ti.com/lit/ds/symlink/tlv9152.pdf#page=9). The catalog limit applies when a signal could exceed a supply by more than 0.5 V. Prevent more than 10 mA input current. Preserve the earlier wiring as evidence only. Do not infer any corrective hardware change on the owner's setup.
## Series R17 and the 220 V sequence

Keep the [E seal](../../engineering/whole-amp/return-carrier/revision-e/evidence/seal.json), [25 local copper comparisons](../../engineering/whole-amp/return-carrier/revision-e/analysis/evidence/window.json), [eight pairs of DC and AC checks](../../engineering/whole-amp/return-carrier/revision-e/analysis/evidence/normal-bias.json) and [75,696 shared pad readings](../../engineering/whole-amp/return-carrier/revision-e/analysis/evidence/thermal-difference.json). Apply [stationary R17 power](../../engineering/whole-amp/return-carrier/heat-e.html#r17) separately. The 1.00 mm gap interrupts the old route. It gives no clearance credit for hazardous voltages. Check the [C and D supply risk](../../engineering/whole-amp/revision-b/control-rail/index.html) and the [timing and detector evidence](../../engineering/whole-amp/revision-b/sequence-protection/index.html) before changing either hold. No board has operating approval.
## Contact and series input check

The [T05-F copper viewer](../../engineering/whole-amp/return-carrier/contact.html#board-inspect) reads the [sealed native project](../../engineering/whole-amp/return-carrier/revision-f/evidence/seal.json). The [identity record](../../engineering/whole-amp/return-carrier/revision-f/evidence/identity.json) covers 28 rejected faults and one accepted benign rename. Compare the [physical mirror test](../../engineering/whole-amp/return-carrier/revision-f/analysis/evidence/pair.json) before attributing a coarse grid difference to routing. Read the [five separate fixed loads](../../engineering/whole-amp/return-carrier/contact.html#power) and [power interruption example](../../engineering/whole-amp/revision-b/transition-fix/index.html). The switch, collapse and installed load are open. No hardware approval follows.
## Three boards and the plug trial

Read the [combined project and limits](../../engineering/whole-amp/revision-b-layout/early-feed.html). The [integrated receipt](../../engineering/whole-amp/revision-b-layout/board-set/evidence/project.json) covers 110 native files. The [alternate Reverb receipt](../../engineering/whole-amp/revision-b-layout/reverb-entry/evidence/project.json) covers 20 files, including the independently refilled board. Check the [local spacing](../../engineering/whole-amp/revision-b-layout/channel-space/index.html), [two moved parts](../../engineering/whole-amp/revision-b-layout/reverb-entry/evidence/reverb-audit.json) and [same-terminal grid comparison](../../engineering/whole-amp/revision-b-layout/reverb-entry/evidence/steps.json). Distinguish the [conditional C12 bounds](../../engineering/whole-amp/revision-b/early-discharge/index.html) from a discharge test. Keep heat, procurement, fabrication, fit and operation open.
## Limits
The owner handles bench work. This review gives no hardware acceptance or permission to fabricate, purchase, upload or apply power. Use China suppliers for all parts.

## FIT-38612d0dcb10

Use [the measured drawing comparison](../../engineering/whole-amp/revision-b-layout/film-fit/index.html) and [native readback](../../engineering/whole-amp/revision-b-layout/film-heat/evidence/power-geometry.json) with parent 4bf7a5ee38d1. The support gap is 6.644 mm. All 59 file checks match except the intended PCB change. Read the [failed lead and spacing cases](../../docs/design-journal/calculations/current-power-packaging.html#film-support). Keep physical fit unresolved.

## CURRENTS-38612d0dcb10

Read [the layer and terminal view](../../engineering/whole-amp/revision-b-layout/current-map.html#view). Compare the [combined load records](../../engineering/whole-amp/revision-b-layout/installed-view/evidence/mated-loads.json) and [film trial records](../../engineering/whole-amp/revision-b-layout/installed-view/evidence/film-loads.json). The full ground plane used 9,796,437 nodes at 0.075 mm for the film board. The selected contact pair includes the movement of J1107. The 132 V Drive RMS current of 0.534177 A increases loss from 1.190 to 3.569 mW on that path. This is a model. The effects-loop tests are separate.

## GROUND-d07216f255a5

Check [the isolated drawing](../../engineering/whole-amp/revision-b-layout/ground-review/power/PowerControl_B.kicad_pcb), [the origin and pad readback](../../engineering/whole-amp/revision-b-layout/ground-return/evidence/power-audit.json) and [the full plane](../../engineering/whole-amp/revision-b-layout/ground-return/evidence/ground.json). One new via and four parallel layers reduce the 132 V Drive path estimate from 3.569 to 2.165 mW at 0.534177 A. A 10 mA reference probe establishes the resistance. The selected operating current is a separate input. Compare the [failed and corrected divider trials](../../engineering/whole-amp/revision-b-layout/ladder-spacing/evidence/rejected.json) before reusing the row spacing.

Read [the control evidence](../../engineering/whole-amp/revision-b/return-safing/index.html), [the 48 feed maxima](../../engineering/whole-amp/revision-b-layout/series-load/evidence/demands.json) and [the eight retained direct runs](../../engineering/whole-amp/revision-b-layout/series-load/evidence/boundary.json). The installed U4 input stays above 13 V at all eight row 61 loads. The common raw rail fails 16 V at +41, +48, +51 and +59 mA. Hold all order and release decisions.

## T05-G drawing and J1102
Compare the [drawing receipt](../../engineering/whole-amp/return-carrier/revision-g/evidence/seal.json), [electrical checks](../../engineering/whole-amp/return-carrier/revision-g/evidence/electrical.json), [geometry](../../engineering/whole-amp/return-carrier/revision-g/evidence/geometry.json) and [plots](../../engineering/whole-amp/return-carrier/revision-g/evidence/apertures.json). The 12 intended open pins and 177 named nets leave 604 connections. G contains 174 front and 114 back positions. Keep G separate from the [control netlist](../../engineering/whole-amp/revision-b/return-control/pin-table.html). Five U10-network pin assignments change. Follow the [reason for the change](../../engineering/whole-amp/return-carrier/revision-g/index.html#led).

At [the +39 mA load](../../engineering/whole-amp/revision-b-layout/series-load/index.html#full39), 336 of 464 J1102 +15 V comparisons exceed 50 mV on the original trace with 50 mΩ per joint. The wider trace reduces the peak to 42.666 mV. The revised U4 branch clears the 13 V limit. Keep the raw 16 V and local trace checks separate. Case 27 required tighter solver tolerances, with both balance results retained. No part of this checkpoint replaces hardware evidence.

## T05-G thermal balance · December 27, 2026

Read [the G model](engineering/whole-amp/return-carrier/revision-g/flow/index.html) and [the source assignments](engineering/whole-amp/return-carrier/revision-g/flow/evidence/sources.json). The assigned 31 nets carry 4.550610 mW in copper. The plated walls account for 0.128570 mW of that sum. The two cooling solutions close within 1 nW at both outer faces combined and each interface. The map check covered all 16 fields, 284 pad groups, 194 terminal groups, 31 modeled and 146 unassigned nets. Mark the U2 peak as a board cell. No junction calculation, test, fabrication, part purchase or operating release.

## FB-461 · Progress for the long runs

Update the [progress table](../../PROJECT_STATUS.md) at each milestone. Keep the 18 signed prototype tasks separate. Each of four switching runs covers 720 cycles at 20 kHz. Report the sum against 2,880 cycles. Count an accepted simulation separately after the stored results pass. Use the original case counts for the winding and board heat comparisons.

## Preamp startup heat · December 27, 2026

Read [four paired 132 V model records](engineering/whole-amp/revision-b/sequence-protection/pass-heat/evidence/stress.json) and [the comparison](engineering/whole-amp/revision-b/sequence-protection/pass-heat/index.html). The original and new abrupt controls both cross the regulator limit. The other three pairs support a fixed-case heat comparison only. No new transient, pulse rating, winding approval or bench evidence.

## T05-H feedback layout · December 27, 2026

The [T05-H layout](engineering/whole-amp/return-carrier/feedback-layout/index.html) follows the FB-460 sheet. All three [footprints](engineering/whole-amp/return-carrier/feedback-layout/evidence/placement.json) now have catalog matches. A fresh copy of all 30 files passed native electrical and board checks, schematic parity and 2,448 plot checks. The only reassigned pin among the original 793 is U1.6. Keep EQMID on U1.7. Hold the physical design and the electrical and thermal checks that require fitted parts.

## Terminal currents and three heat maps · December 27, 2026

Compare [the 220 V and 132 V replays](engineering/whole-amp/revision-b-layout/terminal-flow/index.html). Both matched all 378 archived currents. The earlier ARM64 Clean record exceeded the 0.1 µA limit. Eight net geometries matched the retained paths. Three used the installed copper. At B_PRE the two waveform estimates give 2.154 and 2.550 µW. The 24 load assignments use 19 source files. The [calculated upper estimate](engineering/whole-amp/revision-b-layout/terminal-flow/evidence/envelope.json) is 5.673 µW on 220 V Drive. Hold the residual at DR_HALF.

The [heat map](engineering/whole-amp/revision-b-layout/heat-map.html#view) now includes the wider +15 V layout. The three sets have 321 records, 139,635 land entries, 864 face grids and 240,048 heat-flow tiles. The [land check](engineering/whole-amp/revision-b-layout/installed-heat/installed_peaks.py) keeps the C26 pad result separate from its case limit. No copper, winding or part has gained a physical qualification.

## Completed capacitor comparison · December 27, 2026

The [surface report](engineering/whole-amp/revision-b-layout/installed-heat/reservoir.html) uses both sets of 96 pad responses. Each set has 15,552 calculations with equal lead resistance, 77,760 comparisons with independent leads and 23,328 leakage ceilings. Keep the overlapping counts separate. At 70 °C local air, the combined 132 V Drive case puts 0.81901 W into C30. With C29 at 100% and C30 at 50% of reference conductance, the screen reaches 111.94 °C. It falls to 99.86 °C with 75% at each surface. The film bank changes the uneven case by only 0.038 °C. The 1.0 to 0.5 mm grid change is about 0.10 °C. Do not rely on layout choice alone to correct the hot case.

The [321 board records](engineering/whole-amp/revision-b-layout/installed-heat/evidence/installed-peaks.json) keep the C26 pad below 75 °C. The 100 °C C26 screen applies to the case. The missing-load peak and hot pad are separate predictions. No hardware release follows.
