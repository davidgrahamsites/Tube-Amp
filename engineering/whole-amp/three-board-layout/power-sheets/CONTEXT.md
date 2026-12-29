# Power and Control circuit sheets

Owner: Renegade Power and Control integration.

Inputs: The active Power and Control board, CB-134 component decisions, and the KiCad 10 symbol and footprint libraries. The local table points to the board project's footprint table.

Process: Edit negative_audio_rail.kicad_sch as a standalone circuit. When integrating the sheet, verify the three named nets and account for the rectifier source and project power flags in the complete hierarchy.

Outputs: The editable five-part U7 circuit. Run ../tools/check_power_capture.py to export the drawing and compare it with the board. Use the full hierarchy for whole-board updates once the remaining footprints have matching source.

Human check: Trace NEG_RAW to U7 pin 2, −15 V from pin 3 and ground to the electrolytic positive leads. Confirm the banded end of D208 matches its cathode on the output.

CB-137. aux_rectifier.kicad_sch captures four ST rectifiers and both winding inputs. Renegade_Power.kicad_sym defines the package pins. Open the standalone project for its footprint and symbol tables. check_power_capture.py also verifies this drawing.

CB-144. The rectifier sheet includes all four dual-anode ST parts and the winding and bank connectors. Compare both A1 and A2 and the cathode of each rectifier with the physical PCB.

CB-147. The active rectifier sheet owns JC021. The negative supply sheet owns JC022. Their keyed captures match 17 and 13 schematic pins to the same number of native lands.

CB-172. switch_ports.kicad_sch owns the four switch headers, clamp pairs, pull-ups and RC input networks. Trace each output to its stated U1 receiver on the board. Open its standalone project for local footprint resolution.

CB-175. The active Power and Control root owns switch_inputs, latches_drivers, aux_rectifier and negative_audio_rail. The two supply sheets also keep their standalone project instances. switch_ports is the historical standalone input boundary check.

CB-177. supply_5v owns JC001, both feed resistors, U5 and D206. Trace the banded diode end to +12 V before checking power-down.

CB-187. output_bias.kicad_sch owns the winding landing JP001, rectifier, both filter stages, trim circuit and bias outlet JP002. Check the capacitor polarity and wiper link against the [native drawing](../review/output-grid-bias.svg).

CB-188. Use board-wide names from [the pin map](../review/power-control-root.json) for the active hierarchy. The root checker compares each exported name in full.

CB-192. Read the two optical relay driver circuits on [the editable sheet](relay_current_sources.kicad_sch). The root check verifies identities and exact pad nets. Its default electrical acceptance still requires zero findings. Use the report flag to inspect open interfaces and the [drawing review](../layout.html#cb192) for both current PDFs.

CB-206. upper_power_circuits.kicad_sch links the high-voltage rectifier and smoothing sheet with the elevated heater sheet. power_rail_terminals.kicad_sch and power_winding_terminals.kicad_sch own the board wire-pad instances. Preserve the existing symbol paths. Chassis T1, F2, S2, T2 and L1 remain off-board.

CB-207 adds positive auxiliary protection and filtering, logic decoupling and the positive-audio and ground terminals. Trace C211 polarity and the two diode cathodes on sheet 14 of the published schematic.
