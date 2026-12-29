# KiCad visual review boards

Integration owns this part of the [assembly review](../CONTEXT.md).

## Inputs
Read the reference projects and linked model set from the parent module.

## Process
Keep references read-only. Store visual review files separately. Compare all pads, mounting points and nets.

## Outputs
Local KiCad review files. These files carry no electrical release.

## Human check
Identify the board revision and part orientation. Compare the proposed placement with the electrical source.

## Installed set
Read the [four-board gallery](../view/gallery.html). Compare Main_P1, Panel_P1, PowerControl_P1 and Reverb_B together. Main_B and PowerControl_B show the earlier pair. Keep T05_Return separate. Reverb_B omits R605 only from placement. Leave its contacts for the external load. Panel_P1 uses the [local J902 footprint](Renegade_P1.pretty/CONTEXT.md). See the [process holds](../print.html) and the [DRC receipt](../evidence/drc.json). Keep all seven files on hold.
