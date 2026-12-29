# T05 pad evidence

The pad reviewer owns the original via comparison and the separate outer copper supplement.

## Inputs

The foil supplement uses [the selected geometry](../foil.json) and local plane measurements from the [native results](../../evidence/native.json). The input checks exclude board identity and unrelated routing.

Use [the comparison settings](../options.json) and the [reviewed footprint](../../design/package.py). The source record lists expected centers for the separate board vias at the assumed placement. It does not certify the native board, applied mask or ground returns.

## Process

Follow the [parent checks](../CONTEXT.md). Rebuild only after reviewing a changed input. Retain one current result set.

## Outputs

Read the [foil comparison](../foil.html), [plane drawing](planes.svg), [35 µm results](foil-35.json) and [70 µm results](foil-70.json) separately from the earlier via comparison. Each foil file contains 14 trials on the updated plane model.

Read [the source match](source.json), [calculated rows](results.json), [heat map](heat.svg) and [decision](../index.html). The nominal front copper values cover the positive quadrant in 0.10 mm cells. The figure reflects these values across both centerlines. The source surface reading may exceed the hottest copper cell by the solder drop.

## Human check

Match the two edge powers in each foil file to 1 W. Keep the 25.97 mm² modeled power area distinct from the 25.90 mm² native measurement.

Compare the white rectangle in each diagram with the hole centers. Verify that the selected thermal result comes from the 0.60 mm lands. Match its two ground exit terms to the source power.
