# C148 reflow comparison

The C148 reviewer owns a dimensional check of the held T05-H feedback capacitor. Leave the drawing, global KiCad libraries and the owner's hardware unchanged.

## Inputs

Read the [T05-H contract](../feedback-layout/CONTEXT.md), [sealed checks](../feedback-layout/evidence/seal.json), [China record](../feedback-layout/evidence/34318.json) and [dimension register](dimensions.json). Use only the standard 0603 CL10 family. Keep exact part dimensions separate from the older mounting guide.

## Process

Run `python3 -B check.py` in this directory with NumPy. It checks the H files and existing land, compares the two proposed geometries and verifies the saved results. Use `--record` only when changing the study inputs. Keep manufacturer sources online. Store no copies of their drawings. The reviewer owns the report and the calculation. A board change belongs in a separate, controlled layout.

## Outputs

Open the [comparison](index.html) and [results](evidence/results.json). Neither authorizes assembly or a purchase.

## Human check

Trace both dimension arrows on page 76. Confirm the code 10 body, thickness code 8 and terminal band. Compare mask, stencil and placement capability with the fabricator. Check mounted parts before release.
