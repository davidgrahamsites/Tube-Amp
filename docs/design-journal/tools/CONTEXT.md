# Journal illustration tools

The design journal owns these factories. The engineering modules own the schematics, source models and test receipts.

## Inputs

Use the named sheet revisions and existing drawings in figure_sources.py. The checkpoint and page context files describe physical problems. The journal pages link the tests and tables used for each investigation.

## Process and outputs

Run draw_pedal_jack.py for the J4 crop and matched speaker peaks, render_journal_sheets.py for KiCad artwork and ready_figures.py for the gate-monitor functional drawings. Run illustrate_entries.py to place the illustrations beside each issue. It preserves authored content outside its managed blocks. The evidence plots use the rows and units from the cited table. Run check_illustrations.py to verify coverage, local links, drawing fields and the J4 signal wire. It writes ../figures/coverage.json after all checks pass. The offline browser check, check_journal_reader.cjs, accepts RENEGADE_READER_DEPS as a package path that resolves Playwright and RENEGADE_CHROME as an optional browser executable.

## Human check

Open the CB-427 chapter and calculation page directly. Read the physical problem, follow the pedal tip, internal normal and ground on the black drawing, and compare the simulated speaker peaks against the matched runs. In other entries, follow the figure caption to the original circuit or data. Enlarge a PCB drawing and trace a colored layer through its pads on the black field.

figure_sources.py owns checkpoint-specific drawing sources and native-sheet routes. journal_plot_specs.py selects source-linked result plots. illustrate_entries.py places both kinds of figures beside the corresponding problem statement.
