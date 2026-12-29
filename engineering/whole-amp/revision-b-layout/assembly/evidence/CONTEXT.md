# Assembly review receipts

Integration owns this part of the [assembly review](../CONTEXT.md).

## Inputs
Board files, connector records, drawing dimensions and cabinet studies identified by the owning factories.

## Process
Regenerate outputs with the parent module. Keep reference results and design alternatives separate.

## Outputs
Review data, checks and local display assets.

## Human check
Check the reference count against the three B1-T projects and T05 separately.

## Evidence map
Use boards.json, render.json, panel_identity.json and drc.json to identify each board. The gallery uses all-boards.png and stills.json. The 3D packets and mesh files serve the desktop viewer. Use models.json and chassis.json to identify STEP sources. Read the fit, poses, mating, withdrawal and keying reports before any connector decision. Read allocation.json and harness.csv before counting cable changes. Read production.json and u210_trial.json for the actual plotted comparisons. The reader, hardware, plug and link receipts are software checks only. Keep machine order files outside this folder.
