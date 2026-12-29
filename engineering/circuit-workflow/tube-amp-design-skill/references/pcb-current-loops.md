# Current loops and noise pickup

Use this review before placement, when resuming routing, or when a tube amp hums, clicks or picks up radio signals. Follow the current through the complete assembly. A ground symbol does not show which wire carries the current.

## Trace each state

1. Compare the selected circuit with the saved board. Mark missing or changed parts, connector pins and unrouted returns. Keep proposed paths distinct from existing copper.
2. Draw the outgoing and return currents on the same board and harness view. Include the transformer winding, reservoir, bypass capacitor or clamp that completes each loop. Follow the actual return at the frequency of interest.
3. Mark the nearby receiving path. Start with the guitar jack and first grid, the spring pickup and recovery input, or another high-impedance stage. Include the receiving circuit’s own return.
4. Check the following cases where fitted.

| Circuit | States to compare | What can be missed |
|---|---|---|
| Rectifier | Each charging half-cycle and the interval between pulses | Charging leads can carry short pulses while the reservoir supplies the load. Include the center tap if fitted. |
| Relay | Driver on and coil release | After switch-off the coil can feed a local clamp and another path through the cable. A plain diode can bypass a faster release network. Check contact timing after any change. |
| Heater or transformer | Normal load and winding orientation | A small wire loop can still put a magnetic field through a nearby pickup coil. Check the coil position as well as the lead pair. |
| Input and reverb | Quiet input, reverb active and muted | A drive lead or a shared return can inject noise before the recovery stage amplifies it. |

## Identify how noise gets in

- **Shared wiring.** Mark any copper, contact or wire that carries both a charging or switching current and an audio reference current. Check the voltage drop along that section.
- **Magnetic pickup.** Keep each outgoing path close to its own return where voltage spacing permits. Check the area enclosed by both the source loop and the receiving loop. Compare spacing and orientation near transformers and coils.
- **Electric pickup.** Keep conductors with rapid voltage changes away from high-impedance inputs. Check long parallel runs and unshielded ends.
- **Radiation and reception.** Compare conductor size and separation with the wavelength at the highest significant frequency, including switching edges and ringing. Opposing currents close together partly cancel. Check for current that returns elsewhere through the chassis or another cable. A close pair cannot cancel that component.

Check plane gaps, slots, layer changes and connector pin order. Preserve protective earth, intended chassis bonds, isolation and voltage spacing. Move the circuit path if a required clearance forces a long detour. Adding a plane alone proves no noise improvement.

## Check both directions

1. On the same sketch, trace the nearby circuit as a receiver. For a passive linear reciprocal path, a geometry that couples fields out can couple fields in. Include the area between the pickup leads and the pickup coil itself. Source strength and receiver impedance still set the observed level.
2. Compare the low-frequency path set mainly by resistance with the path at the edge or ringing frequency. Follow the reference under a trace, across connectors and at each layer change. Keep an adjacent return on the same reference where permitted. Reroute the pair together around mandatory slots. Never bridge isolation or add a chassis bond to repair a signal return.
3. Check an open jack, cable shield and chassis panel. A changing voltage drives current through stray capacitance even at an open end. Mark the possible route through the enclosure, cable or another winding. If the pair carries unequal opposing currents, trace the residual current separately.
4. For an electrically small loop with uniform current, compare radiated power at the same frequency and current using the square of the loop area ratio. Use actual length, edge spectrum and wavelength for cables and openings. Keep this estimate out of hum, shielding and voltage-spacing limits.
5. Follow [Transformer loading and coupling polarity](transformer-coupling.md) for the winding, feedback and pickup checks. Mark uncertain routes for verification.

## Use the model within its limits

A simple lumped loop treats magnetic flux as following current instantly. Field propagation takes time. At a single frequency, radiation resistance represents the average power carried away as waves divided by the square of the RMS loop current. RMS means root mean square. Keep this frequency-dependent term out of the parts list. Weak far-field radiation can coexist with strong nearby pickup.

A circuit simulation predicts only the paths it models. For transformer hum include the relevant mutual coupling. For a shared return include its impedance. For electric pickup include the coupling capacitance. Mark unknown coupling as unverified.

## Save the check

Record the revision, switching state, outgoing path, return, nearby sensitive input, shared section or detour, and proposed correction on a marked view. Flag any incomplete loop for review. On an approved prototype, record quiet-input hum and switching clicks separately. Hold the load, control settings and wiring fixed except for the one variable under test. Repeat in the final enclosure. Check radio emissions separately when required.

[Why Isn’t Your Circuit an Antenna?](https://aaron-scher.github.io/circuit-antenna/) · [Source lesson and animations by Aaron Scher](https://aaron-scher.github.io/circuit-theory-radiation/) · [Original video](https://www.youtube.com/watch?v=u-_kvkfE-fo) · [Analog Devices on interference paths](https://www.analog.com/en/resources/technical-articles/proper-layout-and-component-selection-controls-emi.html)
