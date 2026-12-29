# Heat sink comparison results

The thermal reviewer owns this output.

## Inputs

Use the [catalog, trial inputs and channel links](../parts.json) and the records in the [work contract](../CONTEXT.md).

## Process

Regenerate the results with the parent calculator. Use the check mode to catch a changed part or board input.

## Outputs

Read [the numeric comparison](result.json) and the [decision](../index.html). The [reader data](choices.js) contain only the 2.5 mm plate trials with 0.20 K/W additional resistance per block. Compare [compact](compact.svg) and [wide](wide.svg) outlines. The [fin and pad results](passive.json) come from [the passive calculator](../passive.py). Read the [separate decision](../passive.html). Keep source documents at the original publisher.

## Human check

Compare the calculated 75 mm points to the manufacturer curves. Match the first failed junction to a board row and tap.
