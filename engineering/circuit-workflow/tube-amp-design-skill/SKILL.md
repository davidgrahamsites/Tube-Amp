---
name: tube-amp-design-skill
description: Design or review vacuum-tube guitar amplifier simulations. Use for triode and power-stage loading, tube model selection, output transformer and speaker behavior, spring-reverb interfaces, and deciding which audio or fault predictions a circuit model supports.
---

# Tube amplifier simulation

Start with the circuit revision, tube complement, supply and bias topology, transformer taps, speaker, and reverb driver and recovery devices. Name the decision and the observable that would change it. An audio emulation, an electrical stress calculation, and a prototype measurement answer different questions.

## Qualify the device where it will operate

- Read the subcircuit declaration and match each external node by function. EL34 libraries can put the screen second or fourth. Check units, simulator dialect and redistribution terms. Save the model revision with the run.
- Sweep plate current at the intended grid biases and plate voltages. For pentodes repeat at multiple screen voltages. Compare with identified chart points or specimen traces. Report residuals in mA near idle, cutoff, and the low-plate knee. Label any points used to fit the model and reserve independent points for validation when possible.
- When a source supplies a raster graph, identify its electrode connection, calibrate both axes, trace the labeled grid family, and record reading resolution in volts and mA. Preserve the image checksum and coordinates. [Audiomatica EL34 curves by connection](https://www.audiomatica.com/tubes/el34.htm)
- Check grid-current onset and coupling-capacitor recovery during clipping. Check screen current and screen dissipation separately. Include socket and wiring capacitance for a high-frequency claim. A static plate-current match supports only the sampled region and quantity.

## Keep the loads across model boundaries

- Use a coupled reference circuit for the decision under study. Include the following grid and its bias and coupling network, common supply impedance, feedback return, and reflected speaker impedance. Check bias first, small-signal gain and phase next, then transient clipping, recovery or faults.
- For faster audio simulation, try overlapping adjacent triodes where the following grid draws current. A fixed-control passive tone stack can use a loaded two-port. Compare both sides of each cut with the coupled reference at clean and clipped levels. Keep global feedback and supply/load interaction in the comparison. [Zhang and Smith, DAFx 2018](https://www.dafx.de/paper-archive/2018/papers/DAFx2018_paper_25.pdf)
- Select oversampling and decimation from waveform and alias convergence. For startup, ripple and faults, set a maximum transient step from the fastest event, halve the step and compare the limiting peak and its timing. Simulate actual rail sequencing and stored charge for a startup claim.
- With a fixed linear subsystem, matrix elimination can reduce the nonlinear solve. Refresh its coefficients after topology, time-step or control changes that affect them. Confirm a sensitivity prediction with a perturbed circuit run before using it to set a tolerance.

## Model the actual transducers

- Start the output transformer with turns ratio, winding resistance, leakage, magnetizing inductance and relevant capacitance. State load frequency and tap. For saturation, use a nonlinear flux/current relation supported by transformer data; for hysteresis, account for magnetic history. Check at low frequency and the intended drive and DC imbalance. [Paiva and colleagues, transformer comparison](https://research.spa.aalto.fi/publications/papers/jasp-trafo/)
- For spring reverb, check the actual driver, coil impedance versus frequency, return loading, drive current and electrical headroom. Add a measured impulse response or a dispersive spring model when the question concerns audible decay or timing. Identify which tank supplied the measurement. [Spring geometry and measured responses](https://research.spa.aalto.fi/publications/papers/dafx09-sr/)

Save the circuit, source, assumptions, limiting case, acceptance criterion and remaining prototype check with each decision. [Koren’s device equations](https://www.normankoren.com/Audio/Tubemodspice_article.html) · [Test circuits](https://www.normankoren.com/Audio/Tubemodspice_article_2.html) · [Curve fitting and data](https://www.normankoren.com/Audio/Tube_params.html)
