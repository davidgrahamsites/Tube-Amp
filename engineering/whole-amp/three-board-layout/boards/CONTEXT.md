# Native placement candidates

Owner: Renegade prototype integration.

Inputs: ../tools/place.py, project source boards and ../packages/.

Process: Edit the three boards with their paired KiCad projects and matching design rules. Verify changes from ../tools/.

Outputs: Main audio, PowerControl and Reverb placement candidates.

Human check: Inspect ratsnest and connector access before routing. Confirm regulator and PA interfaces against the updated schematic.

CB-128. Renegade_Main.kicad_sch is the root of the editable Main hierarchy under ../main-sheets/. The native PCB and schematic share component identities. Read ../review/main-capture.json for components awaiting placement.

CB-175. Open Renegade_PowerControl.kicad_sch with its board project to review the captured switch and auxiliary supply circuits. Trace the −15 V outlet at JC003. Eighty board footprints still await capture.

CB-177. The Power and Control root owns 58 footprints. Its 5 V drawing includes the actual 19.1 Ω feed and pre-feed discharge connection.
