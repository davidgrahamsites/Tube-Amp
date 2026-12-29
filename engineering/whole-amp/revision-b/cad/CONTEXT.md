# Editable electrical drawings

Owner: Electrical integration. Keep reference drawings and development circuits apart.

## Inputs
Use the [dated board comparison](../index.html#pins) and the [source checks](../drawings/CONTEXT.md).

## Process
Edit the drafting source. Run `issue.py` to stage the drawing. Compare the independent terminal map with KiCad before and after copying. Keep all new CAD separate from the earlier boards.

## Outputs
Keep native schematic projects here. Store reports in [evidence](../evidence/CONTEXT.md). PCB layout remains on hold.

## Human check
Open the project title sheet. Check the revision and the stop notice. Do not use a reference drawing to update a board.

## Main
Open [Main B](main/Main_B.kicad_sch) and [the Main reader](../main.html). Keep J3 and J4 off the board. Check the boundaries at JM906 and JM907 and the two-wire R151 connection. No board is part of this project.

## PowerControl B

Use [power](power/CONTEXT.md) for the 25-sheet electrical study. Keep the local assembly, interlocks and boundary contacts on hold. Check the distinct returns on U210. Check the pin order of U3, U301 and U302 before using any symbol. No board work is authorized.
