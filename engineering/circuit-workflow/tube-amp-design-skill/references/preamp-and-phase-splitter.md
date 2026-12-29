# Triodes, tone controls and phase splitters

## Establish bias before estimating gain

1. Record the local B+ rail and the grid, plate and cathode voltages relative to the same reference. Convert them to plate-to-cathode and grid-to-cathode values for the tube chart. Name the cathode and grid return paths.
2. For a single resistor-loaded, self-biased triode with negligible grid current, use Vpk = B+ − Ia(Ra + Rk) and Vgk = Vg − IaRk. Solve both against the plate family. For a divider-biased grid, retain the divider voltage, its source resistance and any grid current. A direct-coupled follower inherits the preceding plate’s DC voltage. Recheck the operating point after rounding components.
3. At that operating point estimate gm = ΔIa/ΔVgk at constant Vpk and rp = ΔVpk/ΔIa at constant Vgk. Check μ ≈ gm × rp with gm in siemens and rp in ohms. For the positive magnitude of μ use −ΔVpk/ΔVgk at constant Ia. Record curve coordinates and chart precision.
4. For a common cathode, let Re be the external plate resistor in parallel with the next stage’s midband resistive load. For an AC-grounded supply and negligible grid current, Av ≈ −μRe / [rp + Re + (μ + 1)Zk], where Zk is the unbypassed cathode impedance at that frequency. With reactive loads use complex impedances or a frequency sweep. The external AC load line passes through idle with slope −1/Re on an Ia versus plate-voltage plot with bypassed cathode. Keep the tube’s internal rp in the gain calculation. For unbypassed cathodes, also account for cathode-voltage movement when plotting against Vpk.
5. Find cutoff and the approach to grid conduction on the two sides. State input peak, output peak and remaining swing separately. Repeat after sustained drive. A sine wave below clipping and a burst that pushes the grid positive test different regions.

[Bias-line construction, Topic 61](https://www.youtube.com/watch?v=vweUnrfko3Q&t=1723s) · [Bypass and loaded gain, Topic 62](https://www.youtube.com/watch?v=_uf8kCKlV2o&t=1347s) · [Local parameters, Topic 68](https://www.youtube.com/watch?v=oKBMUMhV5u0&t=304s)

## Trace the stage that causes the distortion

Feed a stated pickup source and level into the complete cascade. Record DC bias, small-signal gain and first clipping polarity at each output. Include interstage dividers, frequency-dependent bypass paths, control position and loading by the following grid. A cold-biased stage can run out of swing toward cutoff on one side. Upstream conditioning and later inversion affect which side clips at the speaker. Compare at matched drive or matched output and state which convention you used.

For an inverting triode with its cathode near AC ground, estimate input capacitance as Cgk + Cgp(1 − Av) plus wiring capacitance, using the signed grid-to-plate gain. The grid stopper and source impedance see that Miller capacitance. Check the resulting high-frequency pole and overload grid current separately. In a frequency sweep include the pickup or previous stage and the stopper’s actual position at the socket. [Input grid stopper and Miller effect, Topic 69](https://www.youtube.com/watch?v=tASVzeJLQH4&t=170s)

For a coupling capacitor between two linear stages, find the Thévenin resistance looking out of each terminal with independent sources zeroed. For a single isolated high-pass pole the effective resistance is their sum. For a cathode bypass capacitor find the resistance seen at the cathode, including the tube. Overlapping poles and nonlinear grid current need the coupled circuit.

## Follow the impedances through a buffer and tone stack

For a follower, record the DC voltage feeding its grid, voltage across the heater insulation through startup, loaded cathode swing, and the exact point where output is taken. With a stiff plate supply, stiff grid drive and large cathode resistor, the small-signal output resistance is approximately 1/gm. Include the cathode resistor, tube rp and real drive impedance when those assumptions fail. A split cathode resistor changes the signal at the tap.

For each tone control, use its electrical wiper fraction and taper. Drive the network from the preceding stage’s output impedance and terminate it in the following volume and input network. Record insertion loss and response at the control extremes and at a stated center setting. For an isolated stack comparison, fix the unloaded source amplitude. For a whole-channel comparison, fix the signal at the pickup input. Pass the resulting signal level to the next stage before assigning it a gain target.

[Cathode-follower loading and heater limits, Topic 66](https://www.youtube.com/watch?v=MpoNRExqYPY&t=618s) · [Tone-stack examples, Topic 92](https://www.youtube.com/watch?v=77r5KXvQ5bs)

## Match the phase-splitter analysis to the circuit

A cathodyne uses plate and cathode outputs from one triode. Check the effective AC load on each output, including the following grids and any cathode tap. A long-tailed pair uses two devices. Trace the common tail impedance, drive to both grids, plate loads, feedback injection and any presence network. Specify whether gain refers to one leg or the differential output. With a sine input record each leg’s amplitude, phase, first clipping point and DC bias.

Connect both output-valve grid networks for the large-signal check. Record voltage before and after each coupling capacitor, actual grid current where available, grid bias immediately after a burst and time to recover. The source resistance, grid return, grid stopper and grid conduction all matter. A load-line intercept at zero grid voltage is a warning to examine the driver.

[Cathodyne measurements, Topic 67](https://www.youtube.com/watch?v=4MB5D--iTiA&t=1186s) · [Differential-pair lab, Topic 82](https://www.youtube.com/watch?v=efb6WRAgcr8) · [Push-pull grid clamping, Topic 91](https://www.youtube.com/watch?v=MT_AdnffdwA)
