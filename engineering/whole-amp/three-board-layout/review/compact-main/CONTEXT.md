# Compact Main trial
Owner: Renegade prototype integration. This folder holds the CB-186 Main layout and the matching replacement PA sheet.
Inputs: CB-180 Main trial, the editable Main project, KEMET C4AQ-P package data and the CB-182 loaded-return model.
Process: Run tools/check_compact_main.py with KiCad Python to assemble and check the project. Pass --project followed by an empty directory to keep an editable project there. The created project links to this workspace for its unchanged sheets and libraries. tools/check_compact_gain.py replays the independent electrical model with the cached vendor model files.
Outputs: Renegade_Main.kicad_pcb, main_pa_return.kicad_sch, checks.json and gain-faults.json. The active three-board set remains separately owned under boards/.
Human check: Open the assembled project. Inspect C923 below the board, the four reclaimed positions, the DC resistor and every parked footprint. Review the rail-collapse result before any fabrication decision.
