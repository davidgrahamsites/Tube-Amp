# Placement and harness review — 22 November 2026

Owner: electrical integration. Scope: component-specific constraints passed to PCB and chassis owners. Status: review requirements and identified defects; not a passed placement inspection. Main, Power, Control and Reverb retain their ownership.

## Source basis

[TI OPA2134 datasheet, sections 7.3–7.4](https://www.ti.com/lit/ds/symlink/opa2134.pdf) calls for local ceramic supply bypassing, nearby feedback parts and separation of sensitive input routing from outputs and supplies. It specifies 10 nF in this revision; the project presently uses 100 nF. This review does not silently change the circuit value: verify capacitor impedance, supply layout and stability for the chosen implementation.

[Valve Wizard author sample, practical construction](https://www.valvewizard.co.uk/DHFVP_sample.pdf) supports mounting stopper resistors close to the socket. [Grid-stopper explanation](https://www.valvewizard.co.uk/gridstopper.html) explains RF filtering and parasitic suppression. The 15 mm limit below is a project target, not a universal manufacturer requirement.

[Omron coil-surge explanation](https://www.ia.omron.com/support/faq/answer/36/faq02821/) supports DC coil suppression. Our short coil–diode loop and separation from audio are engineering layout requirements; a diode also changes relay release time, which requires checking in channel/reverb switching tests.

## Component-specific placement contract

| Parts / owner | Required relationship | Evidence needed before acceptance |
|---|---|---|
| C351 / Control U1 SN74HC14N | Short bypass loop from pin 14 through capacitor and local return to pin 7. | Inspect supply and return routes, vias and shared return currents. A nearby body with a long return fails. |
| C352 / Control U2 SN74HC74N | Short bypass loop from pin 14 to pin 7. | Same complete-loop check; do not share a narrow relay-current return. |
| C353 / Control U3 TPS3808G50DBVR | Local supply pin 6 to ground pin 2 bypass. Sense pin 5 and timing pin 4 are distinct functions. | Confirm actual package pin map and quiet sensing/timing route. |
| C610–C615 / Reverb | Allocate a positive and negative supply bypass to each of U10/U11/U12. | Check actual package supply pins, full return loops and net ownership. Value and position alone are insufficient. |
| C605, R607/R608 / Reverb U11 recovery | Keep feedback network close to U11 output/inverting input; minimise sensitive node area. | Trace the actual REC_OUT/REC_FB network and input routing. C605 is a 330 pF feedback capacitor, NOT supply bypass. |
| D331–K1, D332–K2 / Main; D341–K3 / Reverb | Short coil–diode loop local to each relay. Cathode to +12 V, anode to switched coil return. | Verify diode polarity, coil pads, driver return and release/pop behaviour. Keep coil wiring away from high-impedance audio. |
| R36/R37 / chassis EL34 sockets | 1.5k control-grid stoppers at their grid pins; target resistor-to-pin path <=15 mm, preferably shorter. | Installed lead length, sleeve, support and connector placement. Put the PCB harness before the stopper, not after it. |
| R41/R42 / chassis EL34 sockets | 1k/5W screen resistors near screen pins, with heat clearance. | Thermal/dissipation and lead-support review. They are not the control-grid stoppers. |
| R110/R111 / chassis | 1 ohm cathode test resistors with short power return and terminal-local sensing. | Ensure test reading excludes harness/contact voltage drop; verify power rating. |
| Rectifiers, reservoir capacitors / Power | Compact charging-current loops; keep these return currents out of input/reverb recovery references. | Full current-loop and grounding review with transformer harness included. Preserve protective earth. |
| High-impedance input, gain/tone pots / Main | Short controlled signal routes; avoid output, heater, mains and relay-current routes. | Final harness length, capacitance and circuit-response check. Connector access must remain available. |
| Electrolytics, ICs, polymer connectors / all blocks | Separation from tubes, screen resistors, dropping resistors and other hot parts. | Populated thermal review; no universal body-to-body gap proves acceptable temperature. |

## Findings and present state

1. Corrected `../whole-amp/board-plan.json`: its six socket resistors previously all carried the same grid-stopper instruction. R36/R37, R41/R42 and R110/R111 now have separate instructions. Values and nets are unchanged.
2. Existing local-loop repair candidates remain unadopted. See `../whole-amp/pcb-measured-r/review/local-loop-review.md`. Candidate DRC and geometry do not prove schematic parity, socket placement, connector fit or cabinet clearance.
3. Do not use an arbitrary “all capacitors within 3 mm” rule. Acceptance concerns the pin-to-capacitor-to-return circuit and component function. Record actual routed loop geometry, not only centre-to-centre distance.
4. The ten pot harnesses require removable PCB-side connectors under FB-089. Keep nine on Main and RV602 on Reverb. Their new header footprints and cable envelopes have not been adopted.
5. Preserve fixed-cabinet chassis mounting and independent removal of the rear wooden panel. Cable clamps, plug withdrawal space and drill access must be checked together. Actual drill envelope remains pending.

## Next check and human check

PCB owner: reconcile native schematic/netlist with the candidate layout, then record each row's installed/routed evidence and unresolved exceptions. Chassis owner: include sockets and harnesses in the populated assembly before declaring fit. With power isolated and capacitors discharged, the builder must be able to identify each resistor at its intended socket pin, inspect its insulation and remove the rear cover without pulling cables. No installed-hardware check has passed yet.
