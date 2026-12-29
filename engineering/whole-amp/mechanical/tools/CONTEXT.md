# Mechanical study factories
Owner: integration. One job: generate dimensional screens and printable studies from the fit register.
## Inputs
`../fit-register.json`; `../../reverb-600/circuit.json` supplies pot terminal nets only.
## Process
`check_fit.py` checks the original dimensional screens. `panel_study.py` generates panel envelopes and a terminal interface. `print_panel.py` exports full-size and tiled paper PDFs. These factories do not mutate native CAD or approve fabrication.
## Outputs
Generated JSON, CSV, SVG and PDF under `../review/`. Only the register is the dimensional edit surface.
## Human check
Check the 100 mm print bar with a ruler, place the paper against the actual opening and compare real knob/pot hardware before machining.

freecad_probe.py tests the installed FreeCAD Python/native/STEP route using a synthetic coupon in temporary storage. It owns no amplifier dimensions. Retain only its receipt in review/freecad-automation-check.json; read review/cad-toolchain.md for tested versus pending formats.

board_fit_cad.py owns the native/STEP current-board fit diagnostic from ../fit-register.json and ../../pcb-measured-r/review/mechanical-inventory.json. It checks drilled volumes, native reopening, STEP positions/rotation/solids and records explicit missing populations. plot_board_fit.py draws those retained poses. Native files are not fabrication chassis. Human check: compare the board-only trial and excluded service/component volumes with the real cabinet.

check_tool_access.py consumes only the partial drill measurement seam and emits conditional cross-section arithmetic; it never grants access. socket_fit_cad.py consumes the current board diagnostic and socket-fit screen, verifies native/STEP roundtrips and reports only modeled-solid collisions.

FIT-012: bench_tool_access.py reads ../tool-access-study.json, the drill fields in ../fit-register.json, optional precision-driver-candidate.json, native boards and component-owned package contracts. It writes ../review/bench-tool-access.json. bench_access_cad.py verifies that receipt, checks independent solid intersections and writes editable FCStd, STEP and a CAD receipt. No board mutation. Human check: compare each screw approach with the actual populated assembly and fitted bit.

CB-008. Run guard_sink_fit.py with Python to screen the external sink against the cabinet register. plot_guard_sink.py draws the four Boyd checks. The review folder holds the JSON and SVG. Check the Fischer flat-base alternative against the rear cover, airflow and actual removable carrier.

CB-009. rear_cover_geometry.py reads the cabinet register and drawing dimensions. rear_cover_sink.py writes rear-cover-sink.json and the flat-wall versus recessed section. Check the direct A–B reading and the whole guard with the cover on. The ImageGen measurement illustration is a guide to the endpoints.

CB-010. Run recess_template.py to generate the five-page paper fit kit from the CB-009 cover stack. recess_guide.py owns the illustrated guide. Run check_recess_template.py to measure the exported vectors. Print at actual size and record the smallest installed guard gap and cover withdrawal.

CB-109. aux_sink_fit.py reads the existing tray and pocket study plus Fischer and regulator drawing dimensions. plot_aux_sink_fit.py draws the proposed rear profiles and U4 section from its receipt. Check mounting, wiring, ventilation and rear-board occupancy before using the nominal gaps. [Drawing and limits](../../effects-loop/common-buffer/charger-protection.html#cb109).

reservoir_shelf.py places two clamp and can envelopes and the larger auxiliary toroid below the tray. Use the SVG on screen. Confirm the support, guard and speaker clearances on the prototype.

CB-147. Run reservoir_fuses.py after reservoir_shelf.py to screen four discrete fuse blocks below the cans. Check the increase in projection and separate the hardware envelope from cabinet clearance.

CB-151. Run reservoir_stud_bank.py and draw_stud_bank.py for the side-by-side fuse-holder and stud-mounted can trial. The geometry reads the tray recess, earlier transformer and bank envelopes. Check both can orientations, mounting insulation, vent discharge and service access on the prototype.

CB-211 compares the Hammond 372JX drawing to the saved upper tray and summarizes the 54 heater cases. Recompute with check_372jx_envelope.py in the tools folder. Read 372jx-enclosure-heater.json in review. The installed chassis and harness require prototype checks.

check_floor_transformer.py computes drawing-plane clearances. floor_transformer_cad.py consumes that receipt, the received tank dimensions and the reference speaker profile. It reopens both the editable assembly and STEP before recording the 3D checks.

CB-453. speaker_adapter_fit.py uses the cabinet and speaker_adapter_option entries in ../fit-register.json and speaker_adapter_reader.html.in to make the HTML and overview SVG. Print the HTML to PDF using its own A4 landscape page size at actual size without headers/footers or additional margins. Run check_speaker_adapter_print.py on that PDF. Check both scales, the joined outline, and the actual cabinet holes. The two paper halves only show comparison positions.

CB-460. Run check_effects_transformer_fit.py, check_effects_transformer_solids.py with FreeCAD Python, and draw_effects_transformer_floor.py. The solid check opens the existing floor assembly and measures the candidate in memory.
