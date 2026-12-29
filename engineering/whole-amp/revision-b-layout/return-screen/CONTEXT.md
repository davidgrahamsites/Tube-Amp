# Return paths on the fitted electric boards

Layout integration owns the FB-516 ground comparison. Keep the active board revision frozen during this review.

## Inputs
Read the [board receipt](../installed-heat/evidence/revised.json), [assembly projects](../mated-review/CONTEXT.md) and [profile hashes](../build-review/evidence/profiles.json). Use the same thermal interpreter and the pinned LoopViz source from the [current review](../current/CONTEXT.md). Use the saved filled polygons and ground pads. Read the actual KiCad rules with each board.

## Process
Use sheet.py for the adapter to the saved boards. Use project_tracks.py for trace geometry. Keep the nearest ground sheet distinct from the adjacent copper layer. Test continuity, narrow connections and changes in the selected ground sheet. Keep isolated trial files in a temporary folder. Leave the board copies in mated-review untouched.

## Outputs
Read index.html. The evidence folder holds the geometry results. All three boards remain on engineering hold.

## Human check
Trace CLK_CH and the wet command across their own ground layers. Check the feedback and mixer pad gaps against their board rules. Review the physical stack, switching edges, isolation, interference and audio noise separately.

## Repeat the comparison

Use the thermal interpreter and the PYTHONPATH in [the current project setup](../crossings/CONTEXT.md). Run the following scripts from this folder with Python checks enabled.

1. Run check.py and loss.py for the coordinates, necks and DC regions.
2. Run stitch.py to compare the original fills and three additional holes with KiCad 10.0.6.
3. Run reject.py to confirm the first front path fails both creepage rules.
4. Run routes.py to check the revised path on Main and both Power alternatives.
5. Run trim.py, mutual.py and diagrams.py. Use the existing receipts for comparison. The --save option replaces only the current generated receipts.

Use a headless desktop reader for the HTML check. Keep the coverage figures separate from physical performance. Do not transfer a trial to the fitted projects from these tests.
