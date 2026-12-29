# PowerControl B development circuit

Owner: PowerControl electrical design. Keep the board hold in force.

## Inputs
Use the frozen PowerControl pin map and the circuit and package choices under ../../drawings. Review ../../control.html, ../../logic.html and ../../power.html.

## Process
Run the power case in ../../drawings/issue.py. Compare the XML to the electrical definition. Render each drawing and inspect it. Protect any independent edits before issuing a change.

## Outputs
PowerControl_B.kicad_sch, its 24 linked sheets and local KiCad settings. See ../../evidence/power-schematic.json for the complete change register.

## Human check
Check the two bridge anodes, logic returns, supervisor, relay inhibit, parallel cans and negative reserve by pin number. Check the actual terminals, parts and protection before considering construction.
