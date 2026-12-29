# Panel harness interface

Owner: Panel-harness engineering; integration owns adoption into the four-board design.
Job: define a removable, insulated connection between each panel pot and its owning functional block.
Public interface: `harness-schedule.csv` plus the qualification holds in `results.md`.

## Inputs

- `../whole-amp/mechanical/review/panel-pot-interface.csv`: electrical terminal identities; draft physical orientation.
- `../component-selection/evidence/control-panel-parts-2026-11-21.md`: Alpha pot and knob candidates.
- `../whole-amp/mechanical/fit-register.json`: canonical cabinet geometry, owned elsewhere.
- User clarification FB-089, 22 November 2026: insulated field wiring with removable PCB-side connectors; direct wire-to-PCB-pad soldering prohibited. Pot-side plugs/adapters are not required. FB-090 requires component-specific placement review.

## Process

Use `task.md` as the factory contract: inspect each interface, research manufacturer data and supplier evidence, then produce a proposal. Preserve Main/Power/Control/Reverb ownership. Do not alter CAD or promote an unqualified part to released status. Evidence remains in `evidence.md`, `china-wiring-evidence.md` and `placement-review.md`; derived proposals remain in CSV and `results.md`.

## Outputs

- `results.md`: proposed construction, integration holds and acceptance checks.
- `harness-schedule.csv`: ten pot circuits; no released lengths or physical cavity mapping.
- `candidate-bom.csv`: exact candidates and explicit sourcing limitations.
- `evidence.md`: source register and dated observations.
- `china-wiring-evidence.md`: wire/contact compatibility and domestic sourcing holds.
- `placement-review.md`: component proximity contract handed to electrical and chassis integration.

## Human check

With power disconnected and energy discharged, unplug one assembled pot harness. Confirm no bare conductor or pot solder joint can be touched, the pot remains panel-supported, the latch is accessible, and the rear wooden panel removes without disturbing any electrical connection. This check is pending; documents alone do not pass it.
