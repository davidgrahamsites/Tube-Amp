# Cabinet inspection view

The engineering reader owns the controls. The compact model owns geometry and service order.

## Inputs
Read the current [FreeCAD export](../evidence/scene.js) and [fit calculations](../evidence/fit.json). Use the [document standard](../../../../../docs/engineering-reader/document-standard.html).

## Process
Project the visible FreeCAD features in the browser. Keep rotation, layer selection, focus and removals local. Do not edit the original model. Make all features accessible without a network connection.

## Outputs
Open index.html. Keep UI logic and drawing math separate. Never transfer a screen measurement to a part.

## Human check
Find L1 and inspect the distances to the power board. Select KCH1. Check the steps in its removal. Confirm that resetting shows all 71 groups and the speaker again.
