# Cooling evidence

The supply reviewer owns the generated cooling records. This folder has no board or circuit files.

## Inputs

Use the [trial definition](../conditions.json), the frozen [U6 evidence](../../u6/evidence/current.json) and the source hashes in [limits.json](limits.json) and [full.json](full.json). Match the [full supply](../../evidence/carrier-full.json) against the [first 32 simulations](../../evidence/carrier-supply.json).

## Process

Run [qualify.py](../qualify.py), [full.py](../full.py) and [delta.py](../delta.py) using the [parent instructions](../CONTEXT.md). The last check pairs each [full +35 mA row](../../evidence/carrier-35.json) with the +30 mA case. Replace the current record only. A check takes a few seconds.

## Outputs

Read [limits.json](limits.json) for the two tap groups, applied losses, cooling limits, direct comparisons and numerical checks. Read the [earlier report](../index.html) for interpretation. Use [full.json](full.json) for the new +30 mA calculations, [full.csv](full.csv) for all 464 rows and [the full report](../full.html) for the comparison. The first column identifies a board condition. The second identifies its electrical simulation.

Read [step35.json](step35.json) for the paired supply, cooling and return load checks. Read [step35.csv](step35.csv) for the +35 mA board conditions. Use the [new comparison](../step35.html) to distinguish the all-tab and board calculations.

## Human check

Check the restricted case first. Confirm the same 48 misses at +30 and +35 mA. Check the two heat paths at row 102. Use the same electrical hash in both. Compare ripple and total heat separately at C208. Check the proposed case at +35 mA against the 97 °C ceiling. Do not approve a component or release hardware from this model.
