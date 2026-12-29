# LRS case comparison

## Inputs

Use the earlier cabinet solids and manufacturer drawings from the parent report. All lengths use millimeters.

## Process

Run ../fit.py in its own folder. Read the saved hashes relative to Revision B. Each box lists minimum X, Y and Z followed by the corresponding maxima.

## Outputs

fit.json stores the manufacturer dimensions, original and modified gaps, a terminal strip sensitivity and counts from the limited rear grid.

## Human check

Inspect the negative side-mount gaps. Compare the original, fixed, aligned, lowered and grid results. A gap to the outer edge does not represent usable rear-cover clearance.
