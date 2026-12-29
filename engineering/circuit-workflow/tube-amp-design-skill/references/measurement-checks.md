# Measure the circuit and its test path

Use these checks for a gain discrepancy, switching pulse, hum peak, small current or unexpected response on a scope. Keep observations, assumptions and calculations separate. Treat a simulator display in a video as simulation evidence.

## Include the instrument

- Record both test terminals, their return path, the selected winding and the source impedance. Add the cable, probe resistance, input capacitance and any divider or shunt to the model. Repeat without the instrument. Added capacitance can increase the reading at a resonant output.
- For a resistive source at DC, use `Vm = Vs Rm / (Rs + Rm)`. In a single-pole example with a capacitor across the meter, use `τ = (Rs || Rm) C`. Allow 4.61 time constants for a step to settle within 1%. Check the actual settling waveform for coupled poles and ringing.
- Compare a loaded winding with the same termination, drive and probe. Read the input again after reading the output. Bound source drift. Use phase to identify polarity. Use [Transformer loading and coupling polarity](transformer-coupling.md) to refer a load through the correct turns.
- For a speaker, measure voltage and current at the same time. Exclude cable current from the driver measurement. Calculate real power from the average of their instantaneous product. For a pickup comparison, state whether the generator voltage or the loaded jack voltage was held fixed.

## Check each stage

- Trace DC levels and both signal peaks against each stage’s loaded swing. Compare stage gain with the reference at that stage. Check the first point of clipping and recovery. A low final output can follow a clipped stage.
- For an op amp in linear operation, refer input offset to the output through the noise gain. Include both bias currents and actual source resistances. Equal resistances reduce the error only when the currents track. Check the offset return path of each integrator and the stored voltage on each coupling capacitor. See [Analog Devices MT-038](https://www.analog.com/media/en/training-seminars/tutorials/MT-038.pdf#page=4).
- Check a disputed frequency prefix against period, divisions per cycle and time per division. Keep mHz, Hz and MHz distinct. Derive a filter’s half-power point from its gain relative to the passband. Check the [Sallen–Key equations](https://www.ti.com/lit/an/sloa024b/sloa024b.pdf#page=10) against the actual component order and stage gain.
- Check mains frequency and twice mains frequency separately. Measure the baseline with the same range, bandwidth, coupling and time base. Vary one interference source at a time. Check [unequal input impedances](https://www.analog.com/media/en/technical-documentation/data-sheets/ad8226.pdf#page=21) before adding a notch that could remove wanted notes.

## Follow a relay through release

- Mark coil current just before the switch opens. Keep the current direction for the first instant after opening. Mark the new terminal polarity. Report coil voltage and switch voltage with their own references.
- Trace each freewheel path through local parts and the harness. A low clamp across the coil can bypass a faster high-voltage clamp. Model an open branch and a bypassed series resistor. Include driver storage, wiring inductance and clamp energy.
- For constant inductance `L`, winding resistance `R` and fixed opposing clamp magnitude `Vc`, estimate the time from `I0` to `I1` as `(L/R) ln[(R I0 + Vc)/(R I1 + Vc)]`. Use a transient solution when the clamp voltage changes. Record command, coil decay, contact motion, bounce and final signal settling separately. See [TE on relay suppression](https://www.te.com/en/products/relays-and-contactors/electromechanical-relays/intersection/relay-coil-suppression-dc-relays.html) and [TI on inductive loads](https://www.ti.com/document-viewer/lit/html/SNVAA45).
- For an effects jack, test both signs of source DC offset. Separate contact transfer, mute engagement, the held interval and each mute release. Include zero offset as a control. For a future layout, trace the active and release paths with the [current-loop check](pcb-current-loops.md).

## Validate samples before averaging

- Check polarity, reference, range, shunt burden, input limits and settling after a range change. A current-to-voltage stage can saturate before the ADC reaches full scale. Check each analog node.
- Preserve original samples. Flag stale data, missing or unordered times, clipping and incomplete settling. Keep rejected trials out of the accepted average. Retain the reason.
- Use actual timestamps and whole cycles. Estimate amplitude or RMS before averaging repeated sine measurements. For independent equal-variance noise, the standard deviation of a mean falls as `1/√N`. Offset, drift, aliases and coherent interference can remain. Verify the gain and time base independently. See [Analog Devices AN-2003](https://www.analog.com/en/resources/app-notes/an-2003.html).
- Include instrument error, range digits and repeatability in the decision interval. Hold a selection when the interval crosses a limit. Keep simulated faults and generated test records distinct from hardware observations.

## Check the limits of a measurement

- Subtract simultaneous, time-aligned samples before taking the RMS of a differential voltage. Keep the signs and the original channels. Check each channel for clipping. Use a same-signal comparison to measure the residual. Carry gain error, delay and probe loading separately. A common-mode check alone cannot establish the full uncertainty.
- Model each probe position. Moving a probe can change the actual input during the output reading even when the two bracketing input readings agree. For a floating winding with no other path, two identical probes form a series path through their common. Model additional paths explicitly.
- Check whether different leakage inductances and shunt capacitances can give the same loaded gain at the calibration frequency. Compare a second frequency and phase under the stated load. Defer filter selection if the reading and its uncertainty fit multiple models that require different corrections.
- Fit the gain once per starting circuit. Keep the wiper fixed through drift. At each point compute both margins, `reading − lower limit` and `upper limit − reading`. Use the smaller one. A low component setting can give a high output.

## Preserve history through shutdown and recovery

- For repeated overloads, run one continuous circuit through the events and recovery. Keep capacitor voltages, inductor currents and the detector state. Identify the sensor sample phase. Replaying a saved block tests the detector with a repeated input. Compare that estimate with an uninterrupted solution before assigning the crossing to a particular event.
- For a first-order detector that averages squared current with time constant τ, changing the starting RMS estimate from A to B changes its mean square after time t by `(B² − A²) exp(−t/τ)` when later samples stay fixed. Bound the initial state. Repeat the limiting case with a shorter step. If the crossing decision changes, keep it open.
- Distinguish the protection request, actual contact motion, current interruption and final discharge. Bound each time with the sample interval and clock uncertainty. Use a separate synchronized trace for faster events. Keep the last valid time of an interrupted simulation.
- When using a separate passive circuit, list the transferred capacitor voltages, inductor currents, omitted stores and remaining sources. Compare initial energy plus source work with final energy plus losses. Count each interval once. An assumed closed discharge path cannot prove when the device opens, when voltage rebounds or when it is safe to restart.
- Run an independent reference in a fresh simulator process when device or solver settings can persist between circuits. Compare complex gain and branch currents. Record unexpected shunt elements and reject a comparison that uses the wrong circuit.
