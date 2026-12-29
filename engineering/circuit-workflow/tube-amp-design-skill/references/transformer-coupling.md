# Transformer loading and coupling polarity

Use this check when a wiring change alters the level, a feedback loop rings or a pickup gets louder. Pair it with the [current-loop review](pcb-current-loops.md) before accepting placement. Keep the wiring and the model on the same terminal convention.

## Refer each load once

1. Name the driven terminals and the loaded terminals. Call the active turns on those sections N1 and N2. Set n = N2/N1. Record the tap, center tap, unused ends, switch state, cable, probe and load. Use the active half for a half-winding test. A tapped winding may share a conductor and offers no galvanic isolation.
2. For the ideal transformer, the open-circuit voltage magnitude ratio is n. Refer the complex load to the driven side as Z2/n². A parallel R and C become R/n² and C × n². Include winding resistance on the correct side. Calculate the source drop under load. Do not infer the turns ratio from DC resistance.
3. Choose one equivalent circuit. In a linear coupled pair, M = k√(L1 L2) for specified current references, with |k| ≤ 1. The ideal short-circuit inductance seen on side 1 is L1(1 − k²) for negligible winding loss. Record how the leakage is represented. Counting this whole contribution again as added series leakage gives a false resonance.
4. Include magnetizing current, winding loss, stray capacitance and actual source impedance. Vary the termination, probe and lead capacitance. Compare the loaded sweep and a small step or burst. Save the peak frequency, gain, phase, overshoot and decay. Estimate Q from center frequency divided by half-power bandwidth only for an isolated, lightly damped resonance with an appropriate reference. Check saturation separately at the intended flux and bias.

## Check the sign before closing feedback

1. Draw both winding dots. Mark both voltage arrows from dot to undotted end and both reference currents into the dots. Use a positive mutual term for this convention. If the model uses a signed mutual term, apply a reversal once. Reversing the terminals and the coefficient together can hide a wiring error.
2. Test one winding reversal in the model with the other references fixed. The simple isolated transfer should reverse phase by 180° with unchanged magnitude. For series aiding and opposing connections, compare L1 + L2 + 2|M| and L1 + L2 − 2|M|. Account for losses and capacitance when comparing real measurements.
3. Trace the return signal through each inversion to the summing node. A small increase at the output must reduce the driving error where negative feedback is intended. Verify loop gain and phase over frequency and load. Keep unknown phasing unresolved until an approved low-energy polarity test can check it. Never reverse leads on powered hardware.

## Separate mechanisms

- Trace changing current through a possible magnetic path. Trace changing voltage through interwinding, cable and pad capacitance. Mark the victim impedance and the shared return. Compare the sources separately and together with consistent phase. A narrow cancellation can disappear with a different load or lead position.
- For a pair of identical, synchronously tuned, lightly loaded resonators with weak test connections, estimate the coupling magnitude from the mode frequencies as |f₂² − f₁²|/(f₂² + f₁²). Label the in-phase and opposite-phase modes under a stated reference to assign sign. Two arbitrary peaks in a loaded transformer or spring response do not establish k. A phase reading depends on the test circuit and probe polarity.
- Save a marked board and harness view. Mark both windings and both returns. With power removed, vary one spacing, orientation or route at a time for subsequent approved tests. Repeat with the final load and enclosure. Retain raw comparisons, including any failed change.

[Aaron Scher, Resonant Coupling Networks](https://aaron-scher.github.io/microwave-engineering/resonant-coupling-networks/) · [Positive Coupling, Negative Coupling, and All That](https://aaron-scher.github.io/microwave-engineering/positive-negative-coupling/)
