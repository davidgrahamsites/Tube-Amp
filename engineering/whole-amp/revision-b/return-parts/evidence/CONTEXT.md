# T05 comparison evidence

The return parts reviewer owns the two local records.

## Inputs
Use the [report contract](../CONTEXT.md), [10 µH specifications](../parts.json), [exploratory specifications](../lower.json) and [saved waveforms](../../evidence/choke-check.json). The [China adapter](../../kit/mainland.py) supplied the original observations. Each query kept the URL, time, source hash and matching public fields.

## Process
Run [review.py](../review.py) from the study folder. Keep the catalog snapshot separate from the calculations. Two unsuccessful order code searches are negative controls only. No automatic repeat search is required.

## Outputs
Read the [catalog snapshot](catalog.json) and [calculation](comparison.json). The latter binds its source files by digest. Do not transfer fixed-current power to an exploratory inductance.

## Human check
Check one two-piece lead and one five-piece step. Compare the first two cycles to the original waveform summary. Count one switch and one winding per leg.
