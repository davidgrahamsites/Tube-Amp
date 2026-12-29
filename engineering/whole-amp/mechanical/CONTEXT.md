# Mechanical fit module
Owner: Renegade integration agent. One job: determine cabinet fit from traceable dimensions.
## Inputs
`../board-plan.json`, current native board drafts under `../pcb-measured-r/boards/`, cabinet images under `../../solid-state-reverb/evidence/`, supplier snapshots in `evidence/`, and root handoff.
## Process
Edit `fit-register.json` as the single dimensional interface. Keep unknowns null. Run `tools/check_fit.py`; use `tools/panel_study.py` and `tools/print_panel.py` for the separate control-panel proposal; run `tools/service_study.py` for the separate removable-chassis service concept; inspect `review/fit-review.md` and generated screen. No automatic CAD mutation or fabrication release.
## Outputs
`fit-register.json` supplies dimensional facts/unknowns to electrical and mechanical design; `review/` records scoped results. Stable check code is in `tools/`; source material stays in `evidence/`.
## Human check
Confirm actual cabinet/tank identity and measure installed chassis, speaker, tube and transformer clearances before drilling or ordering.

Current user measuring instructions: [illustrated start/end guide](review/measurement-guide-2026-11-21.md). This generated picture is guidance, not dimensional evidence. Preserve the user-reported A/B/C readings until new measurements arrive.

Current received opening/height are recorded under cabinet.user_measurements (FB-073/074). Service constraints live under chassis_service_study; illustration and area checks are not dimensioned CAD or fit approval. No repeat measurement request is active.

Pot harness interface: read [the harness proposal](../../panel-harness/results.md) and its qualification holds before accepting a panel envelope. The mechanical register owns clearances; the harness module owns terminal mapping and connector proposals. Legacy lug/wire rectangles exclude qualified insulated joints and PCB-side mated plugs, cable bends and withdrawal space and cannot establish fit.

Output-protection package and service constraints: [socket-side resistor handoff](review/output-protection-fit.md). No populated chassis/tool clearance is inferred from candidate body dimensions.

PCB envelope diagnostic: fit-register.json/pcb_envelope_study owns trial placement and allowance parameters. tools/board_fit_cad.py consumes the read-only native mechanical-inventory.json from pcb-measured-r and generates review/board-fit-diagnostic.FCStd/STEP/JSON. tools/plot_board_fit.py renders the receipt. Read review/board-fit-review.md: actual board outlines/holes are distinct from unqualified component/support/thermal/tool geometry. Drill clearance deferred by user until November25.

Socket envelope seam: component-selection/socketing/socket-envelope.json is consumed read-only by tools/check_socket_fit.py. review/socket-fit-checks.json compares provisional DIP bodies and holes with native boards; it does not establish populated chassis, retention or drill access.

Updated November24: FB-120 supplies46mm chuck diameter under fit-register.json/drill_tool_measurements. tools/check_tool_access.py generates review/tool-access-checks.json; full tool access remains pending. socket-study.md and tools/socket_fit_cad.py add conservative socket/IC bounds and service space to the existing failing board trial; read review/socket-fit-cad-checks.json.

November27 FB-176/178: bit projection28 mm, tip-to-rear210 mm, widest chuck46.5 mm and motor housing width51 mm received. FB-178 resolves earlier39/46 mm reports. check_tool_access.py records dimensions and handling allowances; housing height/axis offset, chuck length, mounting positions and swept access remain open.

FIT-012: tool-access-study.json owns bench approach assumptions; precision-driver-candidate.json owns optional tool research. tools/bench_tool_access.py reads native boards and component package contracts. tools/bench_access_cad.py checks solid intersections and exports known bounds. Read review/bench-tool-access.html. These interfaces do not replace fit-register.json or grant full access.

CB-272 and CB-273. The floor_transformer_trial entry in fit-register.json sets the trial datums. The power-transformer projection and five-solid FreeCAD model compare locations with the reference speaker. Read [the floor plan](../simulation/main-supply-review.html#cb273) and keep installed cabinet clearances for the prototype.

CB-361. The output_transformer_trial section of fit-register.json owns the 1650HA drawing dimensions and upper-corner trial insets. Run tools/check_output_transformer_fit.py and review [output-transformer-fit.json](review/output-transformer-fit.json) with the [winding and speaker review](../simulation/output-stage-review.html#cb361). Check installed valve, speaker, harness and fastener access before fixing the mounting plane.

CB-388. Read [cabinet speaker candidates and mounting dimensions](../../component-selection/evidence/driver-comparison.html#speaker). Compare the 80 W Chicago opening or removable Ragin Cajun adapter with the received aperture, mounting pattern and component clearances before speaker selection.

CB-453. The Ragin Cajun and commercial adapter are conditional speaker options in fit-register.json. review/speaker-adapter-fit.html contains the full fit brief and two A4 sheets. At prototype fit, compare both existing cabinet-hole interpretations and check projection at the actual magnet location before choosing the part.

CB-460. fit-register.json holds the Hammond 1608A case, slot dimensions and front-floor trial. Use the [floor comparison](review/effects-transformer-floor.html#cb460) before proposing a mount or changing the cabinet.

## Compact layout

Use the [B1 cabinet study](compact/CONTEXT.md) for FB-514. It owns comparative coordinates and fit checks. Keep the measured register and all fabrication decisions separate.
