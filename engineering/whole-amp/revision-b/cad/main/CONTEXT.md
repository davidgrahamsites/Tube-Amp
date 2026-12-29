# Main B development circuit

Owner: Main signal path.

## Inputs
Use the held Main netlist and the change list in [the electrical contract](../../drawings/main_contract.py).

## Process
Run the [drawing check](../../drawings/issue.py) with `main`. Keep the original board, native drawing and parts list intact. Change the owning contract or page factory before regenerating.

## Outputs
Open [Main B](Main_B.kicad_sch) and the [reader](../../drawings.html). Keep these sheets separate from fabrication files.

## Human check
Follow K2 through JM902 to U901. Leave U901 pins 1, 5 and 8 open. Check the open jack and the trimmer strap. Trace the dry return through JM907 and JM901 to JR1. Do not connect either bridge output to GND.
