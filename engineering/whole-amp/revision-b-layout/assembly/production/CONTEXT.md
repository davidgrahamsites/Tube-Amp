# Assembly artwork checks

PCB integration owns the seven review files. The P1 trial uses four boards. Keep the earlier Main and Power drawings and the separate T05 carrier apart.

## Inputs
Use the [review copies](../review/CONTEXT.md), the [channel observations](../../../../../sources/gerberfiles/CONTEXT.md), board model data and the process limits named in the review.

## Process
Plot each revision separately to temporary storage. Keep all fabrication exports local. Read the artwork independently. Relate any unexpected marks, paste, holes and part locations back to the exact file. Preserve instrument and supplier checks as open work.

## Outputs
Retain check results in ../evidence. Remove temporary machine files. The [assembly review](../index.html) owns the human view.

## Human check
Find the pad for J902 pin 1. Check the side and pin order. Compare the nine changed Power holes with their earlier sizes. Keep fabrication on hold.

## Reproduce the comparison
Run from this folder. Set KICAD_CLI to the KiCad 10.0.6 executable. Use the project LoopViz checkout in the return study. Add its src directory, ../reader and ../panel to PYTHONPATH. Use an isolated Python 3.13 environment with the LoopViz dependencies, gerbonara 1.6.3, numpy 2.5.5 and shapely 2.2.0. Keep packages outside this project.

1. Run `python3 -B inspect_job.py`. Use `--save` only to update production.json after an intended input change.
2. Run `python3 -B u210.py`. Use `--save` to update u210_trial.json. The script uses the first receipt and the earlier Power library. It creates a temporary test library and reruns KiCad.
3. Run `python3 -B ../reader/rebuild.py` after checking the sources and KiCad reports. Read [Board checks](../print.html).

The adapter in plot.py owns the short-lived export. transfer.py checks job headers, placements, drill coordinates, profile and test record counts. films.py reads connected artwork. lands.py compares copper and ceramic part locations. legend.py changes the temporary white print only. landing.py and panel_check.py reconstruct the two earlier flags or footprints in private folders. inspect_job.py joins the evidence without creating an order package. The checks cover the seven recorded geometries and do not qualify a different board process.
