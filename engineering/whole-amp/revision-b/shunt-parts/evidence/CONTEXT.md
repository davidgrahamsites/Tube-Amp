# Shunt desk evidence

Owner. Revision B shunt review.

## Inputs
Use the [shunt review contract](../CONTEXT.md). Use only the [listed products](../supplier.py), [maker ratings](../ratings.json), and [upstream model records](../review.py).

## Process
Store the public retail observation separately from calculated limits. Keep the retrieval date and page hash. Exclude session details. Refresh prices only when a supplier decision needs them.

## Outputs
Keep one [retail observation](mainland.json) and one [calculation record](limits.json). These records have no purchase or hardware authority.

## Human check
Compare the stock and single-piece price with the current item page. Check that the product code and maker match. Read both records before proposing a design change.
