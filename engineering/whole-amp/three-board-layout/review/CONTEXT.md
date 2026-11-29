# Placement evidence

Owner: Renegade prototype integration.

Inputs: ../boards/, ../chassis.json and the read-only factories in ../tools/.

Process: Run check_layout.py, check_chassis.py and draw_layout.py with KiCad Python.

Outputs: placement-checks.json, tray-checks.json, placement.svg and independent-review.json. The latter records the external review and its disposition.

Human check: Compare the hash and open-item counts against the boards. Check the restricted rear plug and the minimum clearance on Main.

CB-124: reverb-spacing-controls.json records deliberate native-rule faults. reverb-copper.svg is the native front/back plot. Open layout.html in the parent folder for the seven outstanding connections. The trial comparison and Claude review dispositions are in reverb-routing-review.json.

CB-125 uses placement-checks.json for the current editable route, reverb-spacing-controls.json for all five rule tests and the supplemental creepage findings, and dry-interface-review.json for component data and review disposition. reverb-copper.svg shows the current board.
