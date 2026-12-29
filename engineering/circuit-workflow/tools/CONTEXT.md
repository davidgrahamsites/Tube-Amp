# Circuit lesson calculations

Owner: Circuit workflow. Reproduce worked examples separately from the amplifier.

## Inputs
Read the [channel manifest](../../../sources/mselectronic/manifest.json) and the values shown at the times in the [review](../mselectronic.html).

## Process
Run `python3 -B engineering/circuit-workflow/tools/mselectronic.py` from the project root. Check each chapter against the sample times. Check the filter transfer with the two capacitor node equations.

## Outputs
Use the [illustration results](../evidence/mselectronic.json). Keep real component simulations with the amplifier.

## Human check
Read the gain at 60 mHz on the simulated scope. Check the units against the 5 s per division time scale.

## Audio and grounding review

Read the [source record](../../../sources/rosenberg/CONTEXT.md) and [review](../rosenberg.html). Run `python3 -B engineering/circuit-workflow/tools/rosenberg_review.py --check` for the ground, supply and noise comparisons. Run `python3 -B engineering/circuit-workflow/tools/rosenberg_filter.py --check` for the eight filter cases. To refresh a reviewed input, omit --check. Each tool owns one JSON result under ../evidence/. Compare the two equal-loss cases by hand. Both cancel at the winding while the pair losses differ.

FB-460. Run python3 -B engineering/circuit-workflow/tools/c26_screen.py --check to match 85 saved heat results against their signed hashes. Compare the C26 pad results with the supply study. Keep the actual surface temperature open.
