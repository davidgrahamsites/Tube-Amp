---
name: tube-amp-design-skill
description: Design, analyze or review vacuum-tube guitar amps and their simulations. Use for bias and load lines, preamp voicing, phase-splitter drive, push-pull outputs, power supplies, spring reverb, PCB layout, hum, transformer loading, winding polarity, electromagnetic interference, probe loading, relay release and prototype checks.
---

# Tube amplifier design and simulation

When explaining a result, first describe the situation a player or builder encounters. Trace it through the amplifier stages involved and name the choice it affects. Then introduce the test signal, component labels and equations. Say what a speaker-load simulation can tell the reader about voltage and what still requires listening.

Start with the circuit revision, tube complement, supply and bias topology, transformer taps, speaker, and reverb driver and recovery devices. Name the decision and the observable that would change it. An audio emulation, an electrical stress calculation, and a prototype measurement answer different questions.

## Choose the circuit method

- For idle bias, local tube parameters, coupling and bypass capacitors, channel voicing, tone controls, followers or phase inversion, use [Triodes, tone controls and phase splitters](references/preamp-and-phase-splitter.md).
- For reflected loads, screen dissipation, output drive, rectification, heaters, spring send and recovery or commissioning, use [Output stage, supplies, reverb and commissioning](references/output-and-systems.md).
- For gain errors, probe loading, small currents, hum, relay release or a mute pulse, use [Measure the circuit and its test path](references/measurement-checks.md). Compare the circuit with and without the instrument. Keep physical readings separate from examples and simulation results.
- For a repeated overload or shutdown, [preserve detector and circuit history](references/measurement-checks.md#preserve-history-through-shutdown-and-recovery). For a filter change, [check what the measurement identifies](references/measurement-checks.md#check-the-limits-of-a-measurement).
- Before placing parts or resuming PCB routing, use [Current loops and noise pickup](references/pcb-current-loops.md). Trace each operating state through the boards and wiring. Use the same review for hum, relay clicks or radio interference.
- At placement or routing restart, also check [Transformer loading and coupling polarity](references/transformer-coupling.md). Use it for a new tap, feedback change, resonant peak or unexpected pickup. Save the winding terminals, load, current directions and feedback sign with the loop drawing.
- For a complete amp, work backward from specified speaker power to required grid swing, through the loaded splitter and controls to the pickup. Then work forward at the same settings and mark the first clipping node. Save the decision, named nodes, test conditions and evidence status.

Before buying parts for a revised amp, compare each board position with the circuit actually tested. [Check the purchase list after a circuit change](references/output-and-systems.md#check-the-purchase-list-after-a-circuit-change). For a winding-loss measurement, include the probe load and phase error. [Measure real power in a loose transformer](references/output-and-systems.md#measure-real-power-in-a-loose-transformer).

## Qualify the device where it will operate

- Read the subcircuit declaration and match each external node by function. EL34 libraries can put the screen second or fourth. Check units, simulator dialect and redistribution terms. Save the model revision with the run.
- Sweep plate current at the intended grid biases and plate voltages. For pentodes repeat at multiple screen voltages. Compare with identified chart points or specimen traces. Report residuals in mA near idle, cutoff, and the low-plate knee. Label any points used to fit the model and reserve independent points for validation when possible.
- When a source supplies a raster graph, identify its electrode connection, calibrate both axes, trace the labeled grid family, and record reading resolution in volts and mA. Preserve the image checksum and coordinates. [Audiomatica EL34 curves by connection](https://www.audiomatica.com/tubes/el34.htm)
- Check grid-current onset and coupling-capacitor recovery during clipping. Check screen current and screen dissipation separately. Include socket and wiring capacitance for a high-frequency claim. A static plate-current match supports only the sampled region and quantity.

For a transient that stops at a modeled gate edge, log the final solved time and pin voltages. Some supplier models implement charge with a controlled voltage source and a fixed capacitor. If their series branch enforces a capacitor voltage of Q(V)/C, the terminal current is dQ/dt. A solver with a charge-defined capacitor can use the same Q(V) directly. Preserve its polarity, limits and scale. Check the original and rewritten models at the same DC bias and in a completed control, then compare the switching peak at two time steps. [ngspice manual, charge-defined capacitors](https://ngspice.sourceforge.io/docs/ngspice-manual.pdf)

## Keep the loads across model boundaries

- Use a coupled reference circuit for the decision under study. Include the following grid and its bias and coupling network, common supply impedance, feedback return, and reflected speaker impedance. Check bias first, small-signal gain and phase next, then transient clipping, recovery or faults.
- For faster audio simulation, try overlapping adjacent triodes where the following grid draws current. A fixed-control passive tone stack can use a loaded two-port. Compare both sides of each cut with the coupled reference at clean and clipped levels. Keep global feedback and supply/load interaction in the comparison. [Zhang and Smith, DAFx 2018](https://www.dafx.de/paper-archive/2018/papers/DAFx2018_paper_25.pdf)
- Select oversampling and decimation from waveform and alias convergence. For startup, ripple and faults, set a maximum transient step from the fastest event, halve the step and compare the limiting peak and its timing. Simulate actual rail sequencing and stored charge for a startup claim.
- With a fixed linear subsystem, matrix elimination can reduce the nonlinear solve. Refresh its coefficients after topology, time-step or control changes that affect them. Confirm a sensitivity prediction with a perturbed circuit run before using it to set a tolerance.

## Model the actual transducers

- Start the output transformer with turns ratio, winding resistance, leakage, magnetizing inductance and relevant capacitance. State load frequency and tap. For saturation, use a nonlinear flux/current relation supported by transformer data; for hysteresis, account for magnetic history. Check at low frequency and the intended drive and DC imbalance. [Paiva and colleagues, transformer comparison](https://research.spa.aalto.fi/publications/papers/jasp-trafo/)
- For a switching effects driver feeding a tube stage, match the idle-current and protection data to the selected modulation, active channels and winding. [Switching effects-return drivers](references/output-and-systems.md#switching-effects-return-drivers)
- For an isolated effects mute, check each supply independently, its lowest healthy voltage and the detector delay at the actual discharge slope. [Mute supply loading, dropout and hold-up](references/output-and-systems.md#budget-a-mute-circuit-across-isolated-supplies)
- For a transformerless spring send, compare capacitor-coupled tube drive, series-resistor drive and sensed current at the same source and tank. Trace the separate pedal RETURN if the amplifier has an effects loop. [Spring-send comparison procedure](references/output-and-systems.md#compare-transformerless-spring-sends)
- For spring reverb, check the actual driver, coil impedance versus frequency, return loading, drive current and electrical headroom. Add a measured impulse response or a dispersive spring model when the question concerns audible decay or timing. Identify which tank supplied the measurement. [Spring geometry and measured responses](https://research.spa.aalto.fi/publications/papers/dafx09-sr/)

Save the circuit, source, assumptions, limiting case, acceptance criterion and remaining prototype check with each decision. [Koren’s device equations](https://www.normankoren.com/Audio/Tubemodspice_article.html) · [Test circuits](https://www.normankoren.com/Audio/Tubemodspice_article_2.html) · [Curve fitting and data](https://www.normankoren.com/Audio/Tube_params.html)
