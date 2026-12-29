# Three-board tray projection

## Owner and boundaries

The mechanical integration reviewer owns this local geometry study. The integration owner retains the signed boards, separate Reverb trial, placement decisions and thermal runs. Use the physical design ladder to verify local axes, rigid rotations, projected height, service access and a dimensioned drawing. No drilling, native edits, hardware selection, release or power authorization.

## Inputs

Read the [signed board record](../board-set/evidence/project.json), [three original projects](../boards-review/CONTEXT.md), [Reverb change record](../reverb-entry/evidence/project.json), [separate board](../plug-review/CONTEXT.md), [tray trial](../fit/trial.json), [existing height study](../fit.html), [vent review](../fit/vent/centered.html) and [mechanical contract](../../mechanical/CONTEXT.md). Keep measured or published part dimensions separate from assumed envelopes in [inputs.json](inputs.json).

## Process

- Use [native.py](native.py) as the read-only KiCad adapter. Check the owner’s saved hashes and readback, holes, profiles, connector pins, lands, outer traces, zones and courtyard drawings. Keep equal-axis ovals circular and enclose other noncircular lands by their bounding boxes.
- Use [horizontal.py](horizontal.py) for the decks and vents. Use [orient.py](orient.py) for rigid transforms and projected plug and support boxes. Keep the reflected control as a rejection. Use [window.py](window.py) for motion limits and [mount.py](mount.py) for independent supports.
- Run [study.py](study.py) to assemble the receipt and call [draw.py](draw.py) for drawing output. The [test suite](test_fit.py) recomputes the study and checks bad hashes, negative clearances, limits, coordinates and both drawings.

Run from this folder. The default test only reads files.

```sh
C="$HOME/Library/Caches/RenegadeEngineering/current"
export PYTHONPATH="$C/loopviz/src"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
nice -n 18 "$C/thermal313/bin/python3" -B test_fit.py
```

Use the same interpreter with `study.py --write` only after reviewing source changes. This replaces the local JSON and two SVGs together. Update the HTML by hand. Recheck the links, equations and drawing text at desktop and phone widths. Run scoped ICM from the project root.

## Outputs and decision

Read the [HTML report](index.html), [tray plan](tray.svg), [side views](side.svg) and [source-bound geometry](review.json). Keep the three signed projects unchanged. Reject the centered plug at (9.75, 11.00, 7.70) mm. The Phoenix Contact cross section supersedes this centered assumption. Retain the signed board and the separate Reverb board 59be53dcddeb for comparison. Give all 14 holes independent supports. Keep dimensional uncertainty, temperature, isolation, mechanical load, drill and assembly holds open.

## Offset plugs and follow-up checks

Use [the new plug study](lid.html) and [Power study](power.html) for connector decisions. The former centered drawing remains a failed control. Use the separate Reverb board at X 9.75, Y 11.00, Z 3.90 as an offset sensitivity. Reject the current Main lid height, Power J1105 position and R803/R804 lead pitch. Retain all other checks for the owner’s separate correction study.

- [section.json](section.json) and [power-inputs.json](power-inputs.json) hold source links, dimensions and explicit assumptions. The 3.70/11.30 split is an estimate from the maker drawing. Do not convert it into a measured datum.
- [lid.py](lid.py) screens installed envelopes. [lane.py](lane.py) projects four trial wires to a comparison station. [service.py](service.py) binds the sources, verifies a second step size and draws [lane.svg](lane.svg). Use `offset.py --write` to refresh the [corrected side drawing](offset.svg) from the lid receipt. Run `offset.py` without arguments to verify it. The [lid receipt](lid.json) includes all 25 Main interfaces and the two upright heights.
- [power.py](power.py) uses the same orientation function for the Power study and adds its own connector slot and withdrawal checks. Read [power.json](power.json) for all 26 interfaces and the 20 connector slots. All dimensions there use local Power coordinates.
- From this folder run `nice -n 18 "$C/thermal313/bin/python3" -B test_access.py` after the original test. Use `service.py --write` and `power.py --write` in that order only to replace owned receipts. The printed links and source calculations remain independently reviewable. No maker files or temporary previews are stored here.

## Upright Main trial

Read [the upright header check](upright.html) for Main cfb7a6de0f0c only. Compare [maker and China inputs](upright-inputs.json) with the access trial. Run `nice -n 18 "$C/thermal313/bin/python3" -B upright.py` here to check [the receipt](upright.json). Use `--local-model` to check the installed STEP path. Use `--write` only to refresh this local receipt. Trace J1016 pin 1 and the two locators. Check the projected C16 overlap and the 12.70 mm relaxed wire section before considering any lid height.

## Human check

Trace Power H4 from (3.70, 72.20) to (34.20, 75.45). Verify that H3 differs between decks by 1 mm and H5 falls under JM902. Reproduce the obsolete centered result of 1.80 above Main and 1.80 below the roof. Confirm C601 clearance from the true plug datum. Check the 8.30 nose against the 11.60 needed under the lid. Verify the 42 mm pitch against the shortest 46.50 resistor body. Inspect the wall anchors, wire bends, tool stroke and projection of both vents before considering physical work.
