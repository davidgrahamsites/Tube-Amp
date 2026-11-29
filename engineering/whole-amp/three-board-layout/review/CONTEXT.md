# Placement evidence

Owner: Renegade prototype integration.

Inputs: ../boards/, ../chassis.json and the read-only factories in ../tools/.

Process: Run check_layout.py, check_chassis.py and draw_layout.py with KiCad Python.

Outputs: placement-checks.json, tray-checks.json, placement.svg and independent-review.json. The latter records the external review and its disposition.

Human check: Compare the hash and open-item counts against the boards. Check the restricted rear plug and the minimum clearance on Main.
