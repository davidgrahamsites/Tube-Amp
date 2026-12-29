# T05-B placement overlay

The carrier layout reviewer owns this board overlay. Keep the sealed T05-A carrier separate. The issuing designer owns the candidate parts, schematic, verification and release decisions.

## Inputs

Use the [T05-A factories](../design/CONTEXT.md), the [control change](../../revision-b/control-loss/screen.json), [heat allocation](../heat-inputs/index.html) and a separate staged T05_Return candidate with 61 references. R13 is now 22 kΩ. R15 is 43.2 kΩ from MUTE to ground. R16 is 33 kΩ from MODE_BD to ground. All three use the existing 0603 land pattern. Read the pin map and XML netlist from that staging folder.

## Process

Add the carrier design folder and this folder to the Python import path. Use KiCad Python to call `placement_b.build(stage)` instead of `native.build(stage)`. Alternatively run `placement_b.py STAGE`. Keep the original inspection call. The stage must be outside the project. Use a fresh directory for each trial.

Run KiCad CLI DRC with zone refill, save, all severities and all track errors. Save the JSON as `drc.json` in that stage. Run `check_placement.py STAGE` with LoopViz, sexpdata and Shapely available. The check prints a comparison. The issuing designer checks schematic parity separately.

## Outputs

Write only the staged board and project settings. Keep the [geometry check](evidence/CONTEXT.md) separate. Preserve the original placements. Add two local ground connections. Pass the candidate to the issuing designer for schematic parity and review.

## Geometry changes

Use board coordinates in millimeters from the upper left corner. The KiCad origin offset stays at (90, 65). All 59 original placements, 146 pad entries, 202 trace segments and 61 vias stay in place. R3, R4 and R6 use the same lands. The existing MUTE and MODE_BD traces cross pad 1 of each new resistor at its center. Keep these contacts in any current model that follows trace centerlines.

| Part | Center | Angle | Pad 2 ground via | Front ground run |
|---|---|---|---|---|
| R15 | 57.175, 36.20 | 180° | 55.05, 36.20 | 1.30 mm |
| R16 | 59.65, 24.85 | 0° | 60.475, 23.62 | 1.23 mm |

Each added ground run is 0.32 mm wide. Use a 0.70 mm via with a 0.30 mm drill and tent both ends. These vias connect solidly to In1.Cu and B.Cu. Their zone fills are unchanged. The two holes remove a nominal 0.141372 mm² per ground layer before plating. No change to the 32 exposed-pad vias, bridge, chokes, floating output or 15 V traces.

The only material positive plane change is two clearances in In2.Cu. The filled area falls from 4,070.646650 to 4,068.367900 mm². The combined loss is 2.278751 mm². The remaining difference outside the two local cuts is below 0.0000001 mm² in this refill. The four copper foils remain 70, 18, 18 and 70 µm. The nearest unlike front copper to an added item is 0.85 mm away. The project minimum is 0.20 mm.

Place R15 and R16 labels on the front. Move the U2 label to (63.75, 23.70). Change both board identifiers to T05-B. Keep the power hold and floating output marks. Apply the B tag during population. The comparison checks physical geometry independent of regenerated object identifiers.

## Human check

Follow the MUTE and MODE_BD runs into the two new resistors. Check the local ground vias and the two new clearances in the positive plane. Check all labels and the hold marks on both sides.
