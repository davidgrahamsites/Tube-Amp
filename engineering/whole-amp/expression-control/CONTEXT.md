# expression-control contract

Owner: Renegade integration agent. One job: provide wet-only expression level control with a protected low-voltage pedal interface.

## Inputs
Paths in this contract are project-root-relative unless named as local. Read `engineering/whole-amp/expression-control/requirements.md`, `brain/records/DEC-016-buffered-loop-expression-selector.md` and `engineering/whole-amp/reverb-600/circuit.json`. Local edit surfaces are requirements.md, selector-review.md, ota-review.md, supply-bias-review.md and trim-isolation-review.md.

## Process
User requested PANEL / EXPRESSION selection; exact control circuit and PCB integration are pending. tools/ota_screen.py screens the isolated audio gain cell; tools/audit_ota.py checks its retained evidence. models/ contains manufacturer model inputs and acquisition manifests; results/ contains repeatable run products. supply_probe.py isolates solver behavior; bias_screen.py owns the practical bias candidate; audit_supply_bias.py validates retained evidence while exposing circuit holds. trim_screen.py owns the nominal trim comparison; bias_continuation.py and bias_isolation.py diagnose initialization and settling; audit_trim_isolation.py audits this evidence. No native CAD mutation belongs to these factories. Pedal control/protection is a separate interface from audio gain-cell evaluation within this module.

## Outputs
ota-review.md interprets results/ota-screen.json and ota-audit.json; selector-review.md defines the proposed control interface. The current experiment is not an implemented expression feature. `brain/catalog/FILES.json` indexes roles and hashes; `brain/materials/register.json` identifies the owning material route.

## Human check
Open the local output with its source/reference and confirm revision, unresolved limits and actual part or circuit identity before using it for the build. For native CAD, inspect the render and pin/geometry checks; for runs, inspect assumptions and logs.

VAL-045: tools/settled_bias.py owns powered steady-DC initialization and late-window measurements; tools/audit_settled_bias.py independently validates stationary behavior, KCL, refinement and counterexamples. settled-bias-review.md interprets results/settled-bias.json and settled-bias-audit.json. No cold-start qualification follows from this method.

The protected control-only interface proposal is pedal-port-design.md. It separates selection, smoothing, polarity mapping and existing mute priority, and explicitly retains the passive-pedal tip/ring fault ambiguity and domestic sourcing hold.

references/ owns retained manufacturer jack drawings and the visually checked geometry observation. Exact-part drawing holes remain candidate dimensions until finished-hole/lead tolerances and sourcing are qualified.

VAL-046: power_sequence.py owns diagnostic rail ramps/losses; results retain two failed runs and model limits. integrate_final_mute.py is an explicitly mutating, baseline-guarded native adapter for the spare K3 contact only. audit_final_mute.py verifies the declared two-pin delta and geometry preservation. final_mute_loading.py owns the passive dry-loading calculation. final-mute-review.md is the current interpretation; automatic rail-fault inhibit remains unimplemented.

VAL-049: wet-fault-contract.json owns the passive disturbance scenarios. tools/wet_fault_transfer.py reads and guards native topology; tools/check_wet_fault.py independently checks three cases and timestep refinement in bounded SPICE subprocesses. wet-fault-review.md interprets the current results and rejects a delayed shunt as a complete quiet-fault solution. No CAD mutation belongs to these tools.

## CB-450 reverb pedal control

The [expression control report](expression-review.html#cb450) compares a protected ring-and-tip controller with a four-op-amp difference circuit. The user selected independent full pedal travel in EXPRESSION, automatic panel fallback when the jack is empty, and the existing reverb footswitch in either mode. The reverb board controls wet gain. The pedal cable carries DC. The [control factories](tools/CONTEXT.md) operate on the passive port and the local wet stage. The [evidence register](results/CONTEXT.md) identifies their output and figures. Reproduce the [low-voltage prototype checks](../../../docs/engineering-reader/prototype-checks.html#expression-pedal) with the actual pedal before approving the circuit or board.

CB-471 compares the 100 Ω and 560 Ω wet-output resistors across the saved pedal conditions. Read [the combined circuit test](expression-output-resistor.html#cb471) before using the earlier pedal results to choose R616.

CB-473 defines the [low-voltage full-pedal calibration](panel-wet-calibration.html#cb473). The protected reader selects the control source. The local feedback trimmer sets the full-wet audio level. Check both against the installed pedal and original panel before layout release.

CB-510. The [home check for the panel knob](panel-knob-home-test.html) labels the three loose terminals with an ohmmeter and gives the 47 kΩ loaded midpoint reading. Use the Reverb board’s current parts record for the JR4 omission. An actual measurement and the final board connector are still open.
