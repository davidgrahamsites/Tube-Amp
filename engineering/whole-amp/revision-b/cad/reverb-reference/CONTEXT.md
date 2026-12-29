# Frozen Reverb board reference

Owner: Electrical integration. Preserve the original 55 board positions.

## Inputs
Read [the original pin record](../../index.html#pins). Inspect the archived Reverb pad fields. Retain the old JR4 control and R616 value.

## Process
Run the [reference generator](../../drawings/archive.py) through `issue.py`. Add the Connector_Molex prefix to JR4 only after the five holes and pad geometry match. Resolve the original package libraries by relative path.

## Outputs
Open `Reverb_Archive.kicad_sch` for six schematic sheets. Keep this folder free of board data. This reference is unsuitable for fabrication.

## Human check
Check JR4.4 and JR5.3 for no connection. Trace both K3 shunts. Verify that R601 reads 1.37 MΩ and R616 reads 100 Ω.
