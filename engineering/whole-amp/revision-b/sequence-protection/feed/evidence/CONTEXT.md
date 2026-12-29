# Read the gate feed comparison

The winding reviewer owns this evidence. Keep the separate 1.16 MΩ alternative out of these circuits.

## Inputs

Use the [reference feed procedure](../CONTEXT.md).

## Process

Preserve source identities and the two resistance bounds. Rerun the offline checks before using the figures.

## Outputs

- [Part and stress](stock.json) keeps the typed China catalog reading and resistor stress bounds.
- [Parallel pairs](paired-bodies.json) compares the separate 100 kΩ parts and pack counts. [Broken series path](broken.json) shows the lost minimum load.
- [Signed leakage](leakage.json) brackets the 5 mA crossing in one cold case.

## Human check

Match the resistor suffix, quantity and nominal value. Compare the cold and warm limits separately. No operating permission follows.
