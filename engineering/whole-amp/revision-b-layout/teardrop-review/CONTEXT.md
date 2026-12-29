# B1-T · Fitted boards with selective teardrops

PCB integration owns these three review projects. Keep the T05 carrier separate.

## Inputs
Use the original [B1 drawings](../mated-review/CONTEXT.md), their matching library tables and the [selection rule](../teardrops/native.py).

## Process
Retain all three board names and their schematic and library paths. Keep B1 as the reference. Follow [the checks](../teardrops/CONTEXT.md) before using this revision.

## Outputs
Open [Main](main/Main_B.kicad_pro), [Power and Control](power/PowerControl_B.kicad_pro) or [Reverb](reverb/Reverb_B.kicad_pro). Use [the report](../teardrops/index.html) for actual trace entries. This is a design review. Keep fabrication and power on hold.

## Human check
Open D602 pin 1 on Reverb. Inspect the straight copper taper on F.Cu. Confirm that the drill stayed round.
