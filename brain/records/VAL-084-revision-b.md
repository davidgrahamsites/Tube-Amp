---
id: VAL-084
type: validation
domain: cross-domain
status: documented
updated: 2026-12-25
---
# Review corrections with layout paused

## Scope
FB-363. Work through the [dated review](../../engineering/whole-amp/design-review/index.html) after the [four videos](VAL-083-ms-electronic.md). Keep the originals intact. Save the desk decisions and the evidence for each test.

## Evidence
Read the [revision B report](../../engineering/whole-amp/revision-b/index.html). Use its [file inventory](../../engineering/whole-amp/revision-b/evidence/baseline.json) to check the original drawings and boards. The [bond study](../../engineering/whole-amp/revision-b/evidence/earth.json) separates the historical circuit from the assembly model. The [worksheet](../../engineering/component-selection/current-build/1608a-bench-parts.html#mable-readings) now requires separate error limits. Offline test values are examples.

## Limits
Keep layout on hold. The desk work grants no purchase, fabrication, mains, commissioning or prototype approval. The original physical gate remains the loose winding check. Use the report for unresolved conditions and the project status for the current checkpoint.

## Spring control
The [spring report](../../engineering/whole-amp/revision-b/spring.html) covers two pickup references, both R605 options, a passive cable adapter, the reset interval and all four K3 shunt states. Retain the normal pedal connection. Verify the actual tank and pedal separately.

## Return permission and current

The [direct monitor and clock study](../../engineering/whole-amp/revision-b/phase.html) preserves the failed current and timing cases. Check both audio shunts with the [new capture form](../../engineering/whole-amp/revision-b/mute.html). The examples and switching data are synthetic. T05 stays open.

## Controller update

See the [K3 release, U3 and switch checks](../../engineering/whole-amp/revision-b/control.html). On the 13.2 V input excursion, the first 16 V suppressor missed the 25 ms limit. Use the 18 V part for the fixture. The 25 ms footswitch insertion pulse can toggle the latch. Preserve independent mute and require a clear contact before the proposed arm step. No contact test or board update occurred.

## Controls and the two holds

Read the [logic trial](../../engineering/whole-amp/revision-b/logic.html) for the failed restoration, revised protection and late shutdown. Read the [PCB hold](../../engineering/whole-amp/revision-b/index.html#pause) and [release hold](../../engineering/whole-amp/revision-b/index.html#release) before any future layout work. Original board checksums match. The offline release test rejected all three drafts. No PCB work or fabrication took place.

## Pin identity

Read the [pin comparison](../../engineering/whole-amp/revision-b/index.html#pins). All 680 numbered pad entries have a match or a documented exception. Use the TI SBOS058B no-connect designations at U901. The two original Main trim labels are obsolete. Use the 1.37 MΩ R601 row on Reverb. Repeat identity checks after every electrical drawing change.

### Reverb drawing checkpoint
The [Reverb reader](../../engineering/whole-amp/revision-b/drawings.html) shows 6 archive sheets and 10 development sheets. The respective native exports match 133 and 245 pin records. The corrected JR6 record changes instructions only. Prove the actual conductor mapping and the header orientation. Review the spring change and K3 before any connection. The 24 original boards remain unchanged. T13 remains open for Main and PowerControl.

## Clean controls

Use the [panel study](../../engineering/whole-amp/revision-b/panel.html) for the added C2 and R5 feed. The former 3 ms test missed the 75.57 V pulse at 9.76 ms. The revised 220 nF pair and split 11 MΩ strings retain a 53.53 V warm maximum. One hundred extended warm faults include five late peaks. At 3 pF and 1.5 pF between leads, 46 of 720 signal cases miss 1 dB. Capacitance is a model input. Require actual wire and pot data. T04 still requires the power and speaker corners.

## T08 decisions and controls

Read the [326 positions](../../engineering/whole-amp/revision-b/parts.html) and the [purchase check](../../engineering/whole-amp/revision-b/evidence/purchase-check.json). All 30 open items have a trial or replacement decision. Keep the 19 earlier omissions separate from the three empty heater positions in this revision. Retain the old fields and 51 recovered identities for drawing verification. The buyer now lists zero order for 66 board lines, ten imported lines and 14 harness lines. The headline stock totals still refer to the old selection. The one-stage R909 fixed part is RT0603BRD075K76L. Actual packages, delivered cost, stock, order approval and layout remain open.

## Main B and control wires
The [Main B study](../../engineering/whole-amp/revision-b/main.html) contains 17 sheets. Two KiCad exports match 166 components and 313 pin records. There are 160 candidate packages and six holds. JM031 and JM044 both carry raw CLEAN_OUT. Keep the obsolete FX_SEND instruction out of all harness work. The [drive check](../../engineering/whole-amp/revision-b/drive.html) separates the ideal guard step, the modeled rail, and the warm short. Seven cold starts peak at 14.09 V on the revised gain path. The warm warning at V2 remains open. Use measured winding and control data before release.

## Electrical drawings, December 25, 2026

FB-363. Read [PowerControl B](../../engineering/whole-amp/revision-b/power.html), [Main B](../../engineering/whole-amp/revision-b/main.html) and [Reverb B](../../engineering/whole-amp/revision-b/drawings.html). The 52 sheets yielded 472 component records and 1,050 pins, including 32 deliberate opens. Two KiCad exports matched. The sheet inspections and 680 saved board pads are accounted for. The 563 unchanged pad names include repeated contacts. The 53 changed and 64 retired pads keep every board pair on hold. No PCB, hardware or prototype approval changed.

Reject the five-pin relay logic under a passive open. Check the two six-pin Schmitt gates and both local pull-downs. Keep the 1 nF and 50 µs limits provisional. Verify the input, the K3 contact and the independent mute separately. See [the calculation](../../docs/design-journal/calculations/pa-feed-negative-budget.html#revision-b-permit).

## Heater correction and precision feedback trial

FB-363. Use the [heater check](../../engineering/whole-amp/revision-b/heater.html), [calculation narrative](../../docs/design-journal/calculations/current-power-packaging.html#revision-b-heater), [Main B](../../engineering/whole-amp/revision-b/main.html#loop), [schematic comparison](../../engineering/whole-amp/revision-b/power.html#three), and [parts register](../../engineering/whole-amp/revision-b/parts.html). These supersede the earlier counts above. The 52 sheets now have 478 entries and 1,062 pins including 32 unused pins. At 680 physical pads, 561 pin names agree, 55 differ, and 64 have no new pin. At 326 sites, 224 match value, package and pins, 76 change, and 26 retire. Check 178 additional drawing sites separately. No PCB file changed.

Replace the two 100 Ω preamp midpoint resistors with eight 200 Ω resistors. Keep the separate eight 100 Ω output parts and 24 high-voltage reference parts distinct. The 400 Ω preamp midpoint restores the 7.9569 W warm converter trial. One open elevation resistor leaves only 1.698 V of static margin. Verify the converter, all charging losses, bypass and leakage. The tighter R31 trial uses MBB02070C1003FC100. Check 99.7–100.3 kΩ at 25 °C. Do not infer that the full feedback sweep or the hardware passed from the resistor calculation.

## T09 · December 25, 2026

Use the [removable contact study](../../engineering/whole-amp/revision-b/harness.html). Trace all 62 original wire lands. Keep JM031 and JM044 internal on CLEAN_OUT. Preserve the NT630 returns. Compare both ends of all proposed plugs. Check 146 required blocks among 149 same-size combinations. Independent drawing trials rejected 149 individual substitutions, 13 named faults, and 11 complete reversals. The 1,000 V PC 16 advanced trial uses the matching tin contact family. No physical keys, clearances, terminations, purchase, or power tests are approved. Keep the 13 incompatible switch faults open.

## T10 · Cabinet and controls

Read [the cabinet review](../../engineering/whole-amp/revision-b/cabinet.html) and [the control review](../../engineering/whole-amp/revision-b/controls.html). Compare 2,700 control geometries and 189 lead cases. Start the cold trial with 4 mm sleeves projecting 4 mm. A 5 mm sleeve projecting 6 mm collides. Use the [current control wiring](../../engineering/whole-amp/revision-b/evidence/panel-ends.csv). Sixteen ends moved to match actual clockwise control action. Keep RV602 on its separate three-pin command cable.

Hold the upper tray. The drawing has a 23.4 mm overlap with the full Ragin Cajun cylinder and 49.5 mm with the Seventy 80. Verify the basket, adapter and studs. The front and rear allowances total 0.88 mm more than the 155 mm upper estimate in the adapter trial. The previous three auxiliary shelf trials enter both speaker cylinders. A side-carrier comparison preserves the smaller speaker with a 1.4 mm shift of the fuse holder under the axis test. The 1 mm increase on each block face fails. Of 1,056,972 tube gauge positions, no EL34 clears within the reference tray depth. The 150 mm bracket permits one six-tube row depth behind the deeper small speaker. Keep every support on fixed structure. Guard, heat, wiring, hardware, service and hum checks remain open. No board, cabinet, or mounting change.

## T11 · Access to mounting screws

Read [the service check](../../engineering/whole-amp/revision-b/service.html). Rechecked 312 non-mounting footprints and 14 axes on both sides of the three reference boards. All 62 missing outlines are single wire pads and match the harness register. Keep them as circuit labels only. At PowerControl H5, measure 5.575 mm to the maximum C25 case and 4.575 mm to the drawn courtyard. The measured 28 mm projection is too short. The 4.5 mm round shaft leaves 0.325 mm beyond the proposed handling allowance at the courtyard. With 0.25 mm shift and 0.25° tilt, a 4 mm shaft leaves 0.133 mm. Keep a 46 mm straight reach trial with 2 mm of engagement. The drill still needs outside flange access. Check the swept envelope, actual fasteners, stiffness, insulation, and removal with the complete assembly before release. No PCB layout work.

## T12 · Circuit limits before layout

Read [insulation](../../engineering/whole-amp/revision-b/rules.html) and [current](../../engineering/whole-amp/revision-b/copper.html). The three electrical studies cover 478 parts, 254 connected net names counted by drawing, and 32 open contacts. The nominal in-part comparison flags 41 pad pairs on 15 parts. Review the two-ounce ring conflict at four connectors and the 20 µm minimum plating requirement. Preserve the U210 latch. Treat Viking TR100FBE4R70 as a heat-sink trial for R151. Keep the tap damper off the sense pair. The 61 assigned current trials and 193 individual path checks do not establish finished ampacity or safe insulation. No layout or hardware release.

Use the corrected [tool clearance](../../engineering/whole-amp/revision-b/service.html#margin) at T11. Including tool tilt at the shoulder and shaft rejects 26 prior trials. The 60 mm hand tool retains 13.96 mm axial clearance in the stated case. Test the actual hardware separately.

## T16 · Parts and cost boundary

Read the [one-unit review](../../engineering/whole-amp/revision-b/one.html) and [searchable list](../../engineering/whole-amp/revision-b/one-list.html). The count reconciles 478 drawing positions. The 229 trial order numbers exclude unresolved articles and carriers. There are 34 open groups. Use the dated public records only for estimates. Confirm a delivered Shanghai quote and approval before ordering. The electronic trip model passed the peak screen in 1,024 imposed timing cases. A sustained combined failure overloads a feed resistor. No production, layout or hardware release.

## T16 correction and T17 unpowered checks

Use [the corrected list](../../engineering/whole-amp/revision-b/one.html). The two timing uses now start with the 1% parts in the return report. Keep 5% only at the two 820 pF power bypasses. This supersedes the 229-number and 270-line counts above. The study has 230 numbers, 665 pieces and 271 quote rows. A total of 161 numbers have no supported estimate. Keep 26 indexed mainland identity rows separate from prices. Verify the actual filter grade before selection.

Use [the unpowered inspection record](../../engineering/whole-amp/revision-b/inspection.html) to review 2,136 blank entries. On the drawings, 1,030 assigned pins need 776 links within 254 named nets. Preserve 32 unused pins and the junction at NT630. Match the 180 wire positions plus 3 external controller leads. Eleven negative controls failed as expected. The generator rejected a filled template. No inspection, assembly or commissioning occurred.

## T18 commissioning preparation

Use the [commissioning plan](../../engineering/whole-amp/revision-b/acceptance.html) for separate fixtures, seven reference line points, two modes, service and listening. The 75 records start blank. The power checker accepts four calibrated voltage records from two rates. It uses the FB-344 coherent analysis and the FB-364 loading and reference checks. A generated 20 V peak fundamental at 8 Ω gives 25 W. With a 4.7% second harmonic the total AC result is 25.055225 W. The example error bounds give 24.3503 to 25.6629 W for the fundamental. The software rejected 17 invalid inputs. Its alias control gave 11.0494% versus 4.7%. The instruments were not operated. No hardware acceptance changed.

## December 25 · Commissioning control and restart

The original 45 kHz control added the tone at the lower sample rate only. Corrected the generator and repeated the comparison with the same four input signals. Each has 25.305225 W AC into 8 Ω. The change in apparent distortion remains. See [commissioning](../../engineering/whole-amp/revision-b/acceptance.html). No captured signals were used.

Separate the proposed screen pickups and monitor eight capacitor returns. Count direct and delayed vetoes separately. A four-second delay cannot establish discharge. Keep the original harness, the trial and the controller proof distinct. See [restart](../../engineering/whole-amp/revision-b/restart.html).

Corrected the 5 V doubler trial identification to STPST10H100SF. ST DS13612 lists the PSMC package. The DPAK STPST10H100SB remains in the separate auxiliary bridge. Recreated and matched all 754 warm and 282 startup input digests. The part label did not change the waveform results. Keep both heater paths on hold.

## T06 charge and retained energy
Use [the circuit and fault record](../../engineering/whole-amp/revision-b/charge.html). A welded bypass raised the screen to 674.07 V with both guards open. One modeled guard limited it to 474.28 V. The 36 finite opening trials changed the pulse peak. Treat ideal-switch peaks as timing sensitivity. Check both bleeder failures, each can and actual temperature. Keep all orders, service and layout on hold.

## Preamp supply
[Check the falling rails](../../engineering/whole-amp/revision-b/preamp.html). A shared helper name obscured model identity. Separate the audio and preamp switch models. Rebuilt preamp runs matched all 11 earlier numerical results. Reject the wrong initial rail and excessive current residuals. Require independent reverse protection. Hold power, parts and PCB layout.

### Heater supply decision

Read the [doubler report](../../engineering/whole-amp/revision-b/heater-source.html) for the tested path resistance, voltage, current and bypass assumptions. The PSMC and DPAK diodes give different results. A 97% turns trial missed 9 V and 4 A in separate cases. A steady-state pass can hide a welded bypass. Hold the winding, converter, bypass, package choice and power. The 24-resistor reference on the EL34 heaters remains separate.

## Loaded feedback

Read the [resistance and heat checks](../../engineering/whole-amp/revision-b/feedback.html) and [speaker study](../../engineering/whole-amp/revision-b/speaker.html). Bound R31 at 98.5–101.5 kΩ and the full damper path at 4.465–4.935 Ω. The wider cases missed the limit. Require a heat check before accepting any damper. Keep 25 W on the matched load. The two fitted speaker examples and the simplified coil differ. Check actual impedance and phase.

## Finish the review

FB-375. Use the completed runs to make each decision. Keep unfinished work explicit. End exploratory checks when the disposition is clear. Save one verification of the corrected records. No approval or layout change follows.

## Bounded review

FB-375. [T04, T05 and T06](../../engineering/whole-amp/revision-b/closeout.html) are partial. Retain the 42 joined J1 comparisons, six output rating cases, J4 offset checks, bias reserve, screen rebound and low auxiliary rail. The later sweeps stopped. Keep all three hardware decisions open. Apply [DEC-023](DEC-023-china-sourcing.md) to the entire build. No layout, fabrication, buying or power approval.

## Resume useful corrections

FB-381 and FB-382. Resume the three partial desk tasks. Keep the completed evidence and distinguish the 19 interrupted sweeps. Use new simulations to make specific corrections. Keep actual transformer and amplifier tests, PCB layout, parts orders and release on hold. Source parts in China. Preserve progress before the quota limit.

## T05 · Loose transformer · FB-381

Use the [loaded winding record](../../engineering/whole-amp/revision-b/loose.html) for the separate Rigol method. The 1 kHz model predicts 79.61 mV RMS across the low winding for a 100 mV RMS High Z display. A matched pair of probes still changes the input during the subtraction. Complete the meter and load stages first. Leave the signal test on hold until both probes are verified. The 28 rule cases and both offline page widths use practice data only.

## Fixed trim and screen power · FB-381

[Select timing candidates](../../engineering/whole-amp/revision-b/grading.html) with meter error included. Retain both 1,500 pF and 1,470 pF studies. The [screen trip calculation](../../engineering/whole-amp/revision-b/screen.html) replaces the 500 V ballast estimate with a 515 V check. One original ballast can reach 1.004 W. Compare eight 10 kΩ parts with a larger local reserve. Neither holding time nor electrical safety follows from the gate reserve alone.

## T05 desk decision · FB-381 and FB-382

The [fixed-wiper study](../../engineering/whole-amp/revision-b/filter.html) contains 68 original trials with 42 inside the windows. Keep 1,470 pF plus a separate 820 pF reference as the nominal development trial. [Control the bridge and both shunts](../../engineering/whole-amp/revision-b/settling.html) before transfer. A 330 Ω branch helps charge the input. Its worst tested release with advance bridge mute still reaches 0.379 V. Keep acoustic acceptance, all hardware timing, winding, current, hot-plug and order decisions open. T05 is a desk decision only. The prototype remains at T05. The [revised local guard](../../engineering/whole-amp/revision-b/screen.html#separation) uses two diodes in each supply branch in the fault study. With two 1.25 V drops, both 68 µF and 100 µF markings can fall short. Carry 220 µF at 35 V for comparison.

## J4 power order and China sources · December 25, 2026

Read [the supply comparison](../../engineering/whole-amp/revision-b/jack-power.html). Reserve separate currents for J4, control and restart. A single failed pass element could overdrive the LED. A series pair needs actual dropout and restart evidence. The 0.8 V logic criterion does not cover an absent PVCC rail. Keep the 40 failed pin-limit cases and all startup holds. The new [China records](../../engineering/whole-amp/revision-b/china.html) bring the count to 181 catalog or supplier leads for 230 part numbers. The other 49 cover 79 pieces. Keep 34 open groups, 12 saved zero-stock records and zero approved orders. The source change left the quote and inspection forms unchanged.

## U211 order code · FB-372 and FB-381

Use [TLV1805DBVR](../../engineering/whole-amp/revision-b/logic.html#u211). Only PowerControl sheet 16 changed. All 218 part records matched except the order code on U211. All 504 connector and device pin memberships matched. The full ERC found no warnings or errors. Use [C702104](../../engineering/whole-amp/revision-b/china.html#parts) as a possible China supply route. The ledger retains 665 pieces and zero orders. Keep the dated supplier counts as history. No board file changed.

## U4 and U5 · FB-381

Read [U4 capacitor and switch limits](../../engineering/whole-amp/revision-b/u4.html) and [the 5 V allocation](../../engineering/whole-amp/revision-b/logic.html#budget). C223 raises the trial direct sum to 148.6084 µF. C241 raises the nominal input energy at 27 V to 8.1393 mJ. Keep U4 rows 50 and 51 and the larger printed residuals. The eight matched runs support the sampled current check only. A standby inhibit must interrupt the actual actuator. Both detector latches could read tripped with both wires disconnected and the bus restored. Reject automatic restart. All 896 U5 step checks passed voltage. Only the 512 capped at 152.77 mA passed the feed-current comparison. Keep J4 and bench results separate.

## FB-381 and FB-382 · Pilot and local permission
The direct command restored 11.9611 and 11.9497 V after the 2 ms gap. Reject automatic release. Keep the first timed-out trial separate. Use the [local receiver](../../engineering/whole-amp/revision-b/receiver.html) and the [direct test](../../engineering/whole-amp/revision-b/u4.html#lead). Test four 10 kΩ feed parts and two 68 kΩ pilot returns. The one-short paired estimate is 9.9422 mA. The 500 pF calculation gives 51.01 µs. The 1 nF case misses 60 µs. The 4,096 request patterns include 447 with one accepted edge. Polling misses 150 of 250 short-pulse phases. Keep cold-start authorization, loss retention and the contact interlock open. The speaker meter passed the [synthetic reference](../../engineering/whole-amp/revision-b/evidence/speaker-reference.json). That check uses no real speaker. Keep all orders, layout and power off.

## December 25, 2026 · FB-381 and FB-382 · Bias and shutdown corrections

Use [the bias map](../../engineering/whole-amp/revision-b/bias.html#hold). The warm deck's bias_out is JP027.1 BIAS_ADJ. JP027.2 BIAS_OUT can retain negative bias after main source loss. Keep R440 tied to the protected bus. Review its installed tolerance and the failed cumulative drift cases. The [China lookup](../../engineering/whole-amp/revision-b/one-list.html) has 183 leads for 230 part numbers plus 19 separate search codes. No purchases.

Read [the shutdown trial](../../engineering/whole-amp/revision-b/receiver.html#cases). Fifty-four completed model cases include the direct command, first receiver and revised pilot. A 190 ms second request restarted the first switch. Four comparisons with separate first-edge memory reuse the gap waveforms. Keep startup, loss memory, short pulses and supervision open. The [75 commissioning rows](../../engineering/whole-amp/revision-b/acceptance.html#order) now distinguish these faults, fixed filter gain, actual contact numbers and the resistive load. No hardware results or board work.

## December 25, 2026 · T06 power decision

Use the [loaded supply results](../../engineering/whole-amp/revision-b/aux.html) with the [power drawing](../../engineering/whole-amp/revision-b/power.html#u7) and [China part list](../../engineering/whole-amp/revision-b/china.html#u7). Replace ST L7915CV with TI LM7915CT/NOPB for the trial. All 504 pin memberships remain the same. The 198 V point missed the ST input limit in 48 records. The TI margin reaches 0.187 V. Bound the two heat sinks, loaded return and control supply separately. Keep the interlocks, short-circuit response, sourcing and actual load checks open. Count T06 as a desk decision only.

## December 25, 2026 · T04 resistor reference

Use [the guarded output study](../../engineering/whole-amp/revision-b/envelope.html). The warm model has a 78.4 kΩ fallback path and a separate 76.95 kΩ path. Preserve the muted-channel and 1,500 pF filter assumptions. The final pairs met the 25 W numerical and winding checks. Peak total bank ripple rose to 0.32908 A RMS. Compare real speaker current separately.

## December 25, 2026 · C61 and C72 speaker measurements

Read [the speaker power record](../../engineering/whole-amp/revision-b/speaker-test.html). Keep the 25 W resistor reference. Use signed simultaneous terminal voltage and current records at two rates. Separate channel uncertainty and residual delay. The new file reader rejected 26 generated cases and the calculation checked 243 timing cases. Four edited sheets were preserved. No commissioning records are complete.

## December 25, 2026 · C61 and C72 mounting conditions

Check [the China inquiry and adapter](../../engineering/whole-amp/revision-b/speaker-fit.html). The 6 mm ring misses the two clearances by 0.88 mm in the upper depth trial. In an eight-hole regular pattern the top axis stays at least 7.62 mm above the 295 mm lip. Keep the two hole measurements and both depths separate. Count one hardware group. All 271 quote references are unchanged. The inquiry is unsent.

## December 25, 2026 · Discharge paths on the electrical study

Use the [two independent strings](../../engineering/whole-amp/revision-b/bleed.html). Only the reservoir schematic changed. ERC was clear. All 516 contact assignments matched and the other 24 sheet renders were unchanged. The two four-part chains give 440 kΩ together. Either open leaves 880 kΩ on an intact bank. Keep six intermediate nodes separate. Check direct contacts at C29 and C30. No failed-part rating or safe service time follows. The continuous study includes up to two powered sensors on each rail and discards their sink current. The 1,024 endpoint examples retain the specific divider loads.

Carry 484 drawing positions, 259 named nets and 1,074 pins. Keep the 12 voltage checks and four local termination checks in the 2,160-row [blank inspection](../../engineering/whole-amp/revision-b/inspection.html). Count 671 pieces for one unit under 230 numbers. The previous blank quote changed only from two to eight pieces on the C1759543 line. No wires changed. No purchase, board, assembly or power release.

## December 25, 2026 · EL34 return paths

The [socket review](../../engineering/whole-amp/revision-b/socket.html) finds seven interruptions that remove both control grid returns and twelve that remove one. A source reading cannot prove contact. The former 20 µA common load omits a 2.215 V shift at each pin if split evenly. A separate held 480 V and 375 V study gives 27.10 W on one plate at the 235.4 V fault bias with the full allowance at one pin. Do not infer a simultaneous transient. Include meter loading and both shunts in all seven idle rows. The 75-row record remains blank.

Restore R36 and R37 to the C173144 count. Keep R41 and R42 with the screen group and R110 and R111 with the two unresolved cathode assemblies. Use 230 part numbers for 586 uses and 673 pieces. Keep 35 unresolved groups and 272 blank China quote lines. The [inspection](../../engineering/whole-amp/revision-b/inspection.html) carries 2,181 checks. No contacts, values or purchases have physical acceptance.

## December 25, 2026 · Keep individual grid loss open

The [source and socket comparison](../../engineering/whole-amp/revision-b/grid-fault.html) invalidates the earlier assumption that 20 µA at the bias bus covers 20 µA at the control grids. With R40 open, 242 V, 78.4 kΩ guard, low reserve and the same 20 µA total, moving the load from the bus to the two pins raised the maximum 100 ms plate result from 21.05 W to 26.23 W. Moving it all to V5 gave 31.94 W. A 17.5 µs step confirmed the 35 µs finding. Peak shunt current was 84.47 mA. Keep the two shunts, both grids, detector timing and actual leakage open. The thermal comparison does not define a pulse rating. All tests are models.

## December 25, 2026 · Saved measurements

Use [individual idle data](../../engineering/whole-amp/revision-b/idle.html) with an explicit allowance for opposing current. Keep leakage before and after the stopper separate. The China lot requests remain drafts. Use the [two winding halves](../../engineering/whole-amp/revision-b/winding.html) with the selected CB-349 setting and actual history. The 50 Hz synthetic 546 mA sine produced a 273.98 to 276.02 mA interval. Keep such overlap unresolved. All 75 commissioning entries remain blank. The prototype and PCB remain on hold.

## December 25, 2026 · T04 signal and power decision

Use the [seven 8 Ω ratings](../../engineering/whole-amp/revision-b/envelope.html) to compare the 25 W target. Keep the [14 driver results](../../engineering/whole-amp/revision-b/driver.html) separate. At the matched input and 220 V, the model gave 21.495 W real and 23.356 VA apparent. The simple 8 Ω calculation overstated the result by 12.295 W. The 9 mV peak comparison stayed below 5% terminal voltage THD at all seven points. Keep all four stopped attempts and the 220 V control. The earlier loader looked up the wrong file after the low-line data were saved. Reread both completed files by their actual names and compare circuit identities. Keep the winding, repeated overload and nonlinear speaker decisions open. All 18 desk decisions now have records. T14 and T15 are holds. The four signed prototype milestones stand.

## December 25, 2026 · Grid distribution and continuous winding records

Use [63 quiet comparisons](../../engineering/whole-amp/revision-b/grid-limits.html). The 132 V R40 open with 20 µA at V5 reached 32.052 W over 100 ms and 84.62 mA peak at the shunt. The 242 V D7 and C28 shorts also exceeded 25 W. At 242 V the 2 + 0 + 18 µA trial exceeded the 2 + 2 + 16 µA trial by 70.3 mW. Review each positive current, the common contribution, the meter and the total. Keep 2 µA a trial allocation. The synthetic total stays below 20 µA while V6 alone exceeds its allocation. Check [continuous winding data](../../engineering/whole-amp/revision-b/winding.html#sequence) on the seven recovery rows. The second event was unresolved and the third crossed in both synthetic controls. Keep all 75 actual checks empty.

## December 25, 2026 · Bias history and screen discharge

Use the [fresh schematic export](../../engineering/whole-amp/revision-b/envelope.html#rebuild) for the 14 warm inputs. Keep the five model files private. The [saved source reader](../../engineering/whole-amp/revision-b/bias-source.html) tests 702,768 synthetic histories. In the [fixed source comparison](../../engineering/whole-amp/revision-b/actions.html) the 242 V R40 peak preceded the −30 V request by 7.90 ms. The 100 ms mean changed from 31.527 to 31.464 W. The C28 short changed from 25.131 to 16.707 W. Keep the two original edge rejections and the 15 interrupted extensions separate. No physical changes or approval.

## December 25, 2026 · Early bias source and overload response

Read the [source and action study](../../engineering/whole-amp/revision-b/protection.html). With the added 1.2 V change in 200 ms, R40 at 132 V moved from 32.052 to 20.205 W over 100 ms. The 242 V C28 short still gave 27.459 W. With the preamp cutoff and the same 20 ms primary delay it gave 24.603 W. The six longer controls reached 1.8 s with no higher mean and still held 218 to 233 V. The slow screen action gave 16.182 W at that C28 comparison over the common interval. Keep all settings provisional. The 15 [additional grid cases](../../engineering/whole-amp/revision-b/grid-limits.html#lighter) retain the 22.221 W asymmetric result at 132 V.

The [220 V filter trial](../../engineering/whole-amp/revision-b/filter.html#rating) keeps R909 at 7,851.109 Ω. Increasing the pickup peak by 3.818 µV reduced the 1,470 pF comparison error from 26.018 to 11.213 mW. No production filter choice follows. Read the [one-event and repeated estimates](../../engineering/whole-amp/revision-b/surge.html). The 132 V event reached 274.301 mA against the 275 mA winding comparison. The replay can cross on the second event. Peak plate voltage exceeded 812 V. Do not infer an allowable pulse or duty.

## December 25, 2026 · Primary contact and timing records

Keep the 20 ms contact target. The [matched 242 V D7 short](../../engineering/whole-amp/revision-b/contact.html#phase) at 90° gave 24.62220 W at 20 ms and 24.98411 W at 30 ms over a 100 ms window. At 40 ms all four reference-phase shorts exceeded 25 W. At that delay the extra 2 ms screen command kept the 180 ms comparison at or below 16.210 W. It did not clear full discharge. The [saved timing reader](../../engineering/whole-amp/revision-b/contact.html#clock) identifies a 143 to 151 µs synthetic cutoff as unresolved. The model cannot verify contact movement. The original 330 CAD files including 24 boards still match the baseline.

## December 25, 2026 · Stored charge and the second overload

Use the separate [stored energy calculation](../../engineering/whole-amp/revision-b/storage.html) for the four 180 ms endpoints. The 32 passive comparisons gave up to 8.400852 J in the second discharge resistor including the first interval at the smaller step. Keep the 13.76 J planning case. The isolated return left up to 43.913 V at the preamp after 12 s. Hold SCR release, discharge time and restart. None of the 11 diagnostic trials completed the earlier full trajectory.

At 64 steps per cycle, the [two uninterrupted overloads](../../engineering/whole-amp/revision-b/surge.html#double) gave 274.989827 mA at 220 V with the high error allowance. Repeating the first block gave 275.001529 mA. Keep the decision unresolved. Initial state and recovery matter. The [model rebuild](../../engineering/whole-amp/revision-b/envelope.html#rebuild) verified 13 saved studies using fresh model inputs. No simulated result clears a physical check.

## December 25, 2026 · Detector history and loose transformer records

At 220 V with the 64-step continuous waveform and high error allowance, an [increase in the starting estimate](../../engineering/whole-amp/revision-b/surge.html#history) of 18.225 µA can cause a crossing. The ±0.5 mA sensitivity test kept 220 V unresolved. Check 72 independent recurrences. The fresh rebuild now covers 14 affected studies.

Read [simultaneous normalized CSV](../../engineering/whole-amp/revision-b/loose.html#wave) before entering a T05 output. The two opposite 0.79 V RMS practice signals gave 1.58 V RMS. The file reader passed 27 synthetic cases and rejected 20 malformed or unsuitable files on the analytical tests. It does not operate the Rigol or Siglent. No physical reading was added.

## December 25, 2026 · One gain with three windings

The [matched winding study](../../engineering/whole-amp/revision-b/winding-gain.html) holds the loose 1 kHz indication at 15.711341438 V/V. With 1,470 pF and 820 pF in the full return, the worst 20 kHz margins are +0.345 V, −7.773 V and −16.900 V. Check both boundaries on every case. The first low case for 500 pF reached the upper half of the window. The 1,000 pF low case exceeded the upper boundary. All 78 earlier signed margins reproduced. Keep the original winding measurement plan and defer part selection. Isolate the AC checks from the persistent simulator shunt option.

## December 25, 2026 · Completed two-event comparisons

All three [finer overloads](../../engineering/whole-amp/revision-b/surge.html#resolution) completed to 1.1 s. The 128-step high sensor cases reached 280.084653, 275.055685 and 278.842661 mA at 132, 220 and 242 V. At 220 V, the 64-step result of 274.989827 mA missed the crossing. The 128-step case first crossed at 830.84375 ms, during recovery. Keep the 220 V crossing unresolved. A ±0.5 mA opening estimate puts the 220 V upper and lower bounds on different sides of the comparison. The other two high cases crossed at both resolutions. No bench waveform, winding rating, thermal measurement or trip actuation follows.

The [T05 matched gains](../../engineering/whole-amp/revision-b/winding-gain.html#filter) still require a real winding model. The [solver comparison](../../engineering/whole-amp/revision-b/evidence/loose-solver.json) reproduced a persistent 10 fF shunt setting. Run loose AC first in a fresh process to preserve the intended circuit.

The temporary rebuild verified 14 base and guarded inputs, five deliberate changes and 15 saved studies. The three finer runs added 1,482,559 samples and rejected 39 changed records.

## December 25, 2026 · Transfer the methods to the tube skill

Use the [revised measurement method](../../engineering/circuit-workflow/tube-amp-design-skill/references/measurement-checks.md#check-the-limits-of-a-measurement) for ambiguous gain, moving probes and fixed trim. Preserve [detector and discharge history](../../engineering/circuit-workflow/tube-amp-design-skill/references/measurement-checks.md#preserve-history-through-shutdown-and-recovery). The [manifest](../../engineering/circuit-workflow/evidence/tube-amp-skill.json) records eight identical project and installed files. The two skill validators and 23 local links per copy passed. The earlier six-lesson receipt remains historical. No project values or simulated approvals were inserted into the skill.

## December 25, 2026 · Preserve recovery coverage

Read [the sample coverage decision](../../engineering/whole-amp/revision-b/winding.html#coverage). A 1 ms synthetic ending left 9,568 of the requested 9,600 samples unavailable. Both 50 and 60 Hz examples reached the comparison in the full files. A shorter file ending just after a confirmed crossing retained that result and flagged the missing coverage. Treat 300 ms as a software test parameter only. All 75 commissioning lines remain blank.
