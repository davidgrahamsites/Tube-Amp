# Trial checks and visual review
The trial owner retains one current KiCad extraction and its page view.

## Inputs
Use the [trial schematic](../01_filter.kicad_sch) with the sealed G hierarchy.

## Process
Run [verify.py](../verify.py) from the parent directory. Compare the trial against the original XML plus the intended branch. Check all 20 sheets with all ERC severities. The verifier exports all sheets to SVG and keeps the one with the three trial references. Run `node render.js` in the parent folder to make the two PNG views in a headless browser. Inspect the complete rendering and the U1B detail.

## Outputs
Read [the extracted differences](verification.json), [the KiCad plot](sheet.svg), [the complete page](full.png) and [the U1B detail](detail.png). Other sheets remain in the source hierarchy.

## Human check
Read R219 and R220 separately. Confirm the FB junction, COMP label and ground end of C148 remain visible. Retain open footprint warnings for all three parts.
