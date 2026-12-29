# Native placement candidates

Owner: Renegade prototype integration.

Inputs: ../tools/place.py, project source boards and ../packages/.

Process: Edit the three boards with their paired KiCad projects and matching design rules. Verify changes from ../tools/.

Outputs: Main audio, PowerControl and Reverb placement candidates.

Human check: After placement resumes, compare the groups on each board with the schematic before routing. Use the [functional placement review](../layout.html#functional-placement) and inspect connector access. Confirm regulator and PA interfaces against the updated schematic.

CB-128. Renegade_Main.kicad_sch is the root of the editable Main hierarchy under ../main-sheets/. The native PCB and schematic share component identities. Read ../review/main-capture.json for components awaiting placement.

CB-175. Open Renegade_PowerControl.kicad_sch with its board project to review the captured switch and auxiliary supply circuits. Trace the −15 V outlet at JC003. Eighty board footprints still await capture.

CB-177. The Power and Control root owns 58 footprints. Its 5 V drawing includes the actual 19.1 Ω feed and pre-feed discharge connection.

CB-206. The Power and Control schematic now represents 110 of 129 PCB footprints. Export the root and run check_control_root.py --report-open-erc to compare instance paths and physical pad nets. The partial schematic still has four relay-interface ERC findings.

The CB-207 Power and Control drawing has 123 electrical references. Compare the 269 electrical pad nets with check_control_root.py. R801 and R802 still need their PCB symbol links. Record these with --report-missing-links and the existing driver findings with --report-open-erc.
