# Expression circuit experiment factories

Owner: expression-control. Inputs: ../models/LM13700.MOD, ../../../solid-state-reverb/simulation/models/OPAx134.LIB, ../requirements.md and ../selector-review.md.
Process: ota_screen.py owns the standalone manufacturer-model audio gain-cell experiment and bounded subprocess execution. It does not implement pedal protection or a complete control circuit. Output: ../results/ota-screen.json, retained decks and solver log. Stable tool/model inputs stay separate from generated evidence.
Human check: inspect rejected cases, model limitations and ideal bias/trim assumptions before choosing an actual component or copying a circuit into KiCad.

Additional factories: supply_probe.py diagnoses the old low-supply timeout without changing physical components. bias_screen.py replaces ideal currents with a PNP/servo/current-mirror candidate using the primary Diodes card; audit_supply_bias.py owns integrity and bounded numeric checks, reporting unresolved cases separately from evidence success. Public seam is the JSON case/deck/report format; the original ota_screen.py stays unchanged for VAL-042 provenance.

VAL-044 factories: trim_screen.py consumes bias_screen.deck/measure through bounded child processes and writes trim-* evidence. bias_continuation.py derives solver hints only; bias_isolation.py owns five causal fixture/substitution checks. audit_trim_isolation.py checks retained hashes and numeric evidence, preserving failed cases and distinguishing diagnostic substitutes from real hardware.

VAL-045: settled_bias.py consumes bias_screen.deck and adds a DC-only stimulus plus explicit two-stage settling. It writes settled-* decks/logs and settled-bias.json. audit_settled_bias.py owns independent metric/integrity acceptance and false-success controls. Neither changes native CAD or earlier evidence.

VAL-046: power_sequence.py writes sequence-* diagnostics and power-sequence.json. final_mute_loading.py writes the passive dry-loading calculation. integrate_final_mute.py is the only native-writing adapter here: explicit --apply, immutable baseline guard, three-file scope, receipt, no full-project regeneration. audit_final_mute.py accepts fresh before/after XML/ERC and after DRC paths, checks exact pin deltas and preserves failed simulations. It writes final-mute-audit.json without changing CAD.

VAL-049: wet_fault_transfer.py reads ../wet-fault-contract.json and ../../reverb-600/circuit.json via the declared relative path, then writes ../results/wet-fault-transfer.json. check_wet_fault.py uses a separately specified passive SPICE network and the shared spice_runtime adapter, comparing retained analytical outputs and writing wet-fault-crosscheck.json. Native topology guards and the review delimit scope; neither tool changes CAD.

## CB-450 control and wet-audio factories

- [check_pedal_port.py](check_pedal_port.py) takes the passive pedal, jack, resistor and switch assumptions and the settled wet-cell reference. It writes [pedal-port-validation.json](../results/pedal-port-validation.json) with the ratio-reading candidate, modeled contact and cable faults, source selection, smoothing and an independent solver cross-check.
- [check_analog_pedal_command.py](check_analog_pedal_command.py) reads that port receipt, the settled circuit and the hash-checked TI TLV9062 model. It writes [analog-pedal-command.json](../results/analog-pedal-command.json) with loaded DC commands, endpoint bias currents, fault results and the output-swing model discrepancy.
- [check_loaded_expression_audio.py](check_loaded_expression_audio.py) couples the settled cell and the whole-amp small-signal model, checks the original connected response and writes [loaded-expression-audio.json](../results/loaded-expression-audio.json). [plot_loaded_expression.py](plot_loaded_expression.py) reads that result and regenerates the [1 kHz wet-level figure](../results/loaded-expression-1khz.svg).

Human check. Compare the command at heel, midpoint and toe with the resulting wet voltage. Verify the cable remains a DC control and the separate footswitch shunts the wet path. The [bench checks](../../../../docs/engineering-reader/prototype-checks.html#expression-pedal) specify the unplug and fault cases.

CB-471 uses [check_expression_output_resistor.py](check_expression_output_resistor.py) to repeat CB-450 with the original SiC and US1G model files, then changes the single R616 line. [plot_expression_output_resistor.py](plot_expression_output_resistor.py) plots loudspeaker gain and mute leakage from the paired results.

CB-473 uses [check_panel_wet_calibration.py](check_panel_wet_calibration.py) to set the wet converter’s feedback resistance against the legacy 1 kHz panel reading. [check_panel_wet_commands.py](check_panel_wet_commands.py) applies the protected reader’s command bounds to that setting. [plot_panel_wet_calibration.py](plot_panel_wet_calibration.py) draws the simulated gain difference across the frequency sweep.
