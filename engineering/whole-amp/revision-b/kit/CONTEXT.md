# One amplifier

Owner: Revision B parts review. Keep the older purchasing records unchanged.

## Inputs
Use the three marked schematic inventories, the harness contact map, the socket plan, the single build scope and the mainland public listings.

## Process
Match each position to one use. Count plugs and occupied contacts separately. Keep retail quantities, bench fixtures and fabrication holds separate. Make no purchases. Leave all layout work paused.

## Outputs
Keep the reader in ../one.html. Save parts, fit, price and hold records in ../evidence. Save no credentials or supplier carts.

## Human check
Compare U900, U901, U631, both ends of a pot and both tap damper parts to the drawings. Check one pack calculation on the supplier page. Stop if a trial, alternative or bench sample becomes an order.

## Replay

Use Python 3.11 or later. Run `python3 -B build.py --check`, `python3 -B verify.py` and `python3 -B listing.py --check` here. The overall reader check supplies RENEGADE_READER_DEPS and RENEGADE_CHROME for `node lookup_check.mjs`. To refresh from the fixed inputs use the two --write options in the same order. The blank quote sheet is generated. Keep a filled copy outside the evidence directory. Use `python3 -B billing.py /path/to/copy.csv` to check it. The tool cannot send a quote, access a supplier account or approve spending.

Inventory owns the 484 drawing positions, the 56 cable ends and the separate reader plug. Additions owns other known demands. Service and scope own interface requirements and deferred groups. Fabrication checks schematic hashes only. Retail handles pack arithmetic. Records reads earlier dated offers. Candidates verifies the U4 network and summarizes the control module's 1,024 discharge cases.

Keep one-mainland.json and one-sources.json as source observations. The optional mainland.py adapter accepts a local list of part numbers in JSON and a scratch directory. It reads one public search page at a time and stops at a redirect or access block. Preserve the dated record on a failed lookup. Reconcile manufacturer, suffix and package before incorporating a new observation. Do not use an unrelated part to fill a gap.

Use the corrected one-stage timing parts in additions.py. Start with two 1% grades for the filter. Keep the two 5% 820 pF power bypasses separate. Recheck the actual filter grade, winding and gain after calibration. The 26 indexed mainland identities carry no price credit by themselves.

## China sourcing

Read [DEC-023](../../../../brain/records/DEC-023-china-sourcing.md). Use china_routes.py for listing categories, china-terms.json for search terms and china_terms.py for the quote fields. Keep source observations in ../evidence/china-observations.json. Run build.py and listing.py in that order. Built-in checks preserve recorded quotes. Check one zero-stock transformer and the two filter alternatives in [the report](../china.html). Confirm actual delivery to Shanghai separately.

The December 25 extension adds 12 exact catalog leads for 30 pieces. Preserve the original quantities and costs. Keep unquoted parts separate from the 12 zero-stock records. Keep J4 and other trial parts outside the counted 673 pieces until they have an assigned position and approval.

Match U211 to TI TLV1805DBVR and verify LCSC C702104 on the [China list](../china.html). The replacement form check in build.py accepts the exact previous blank with only this spelling change. Keep any filled record intact. Verify the China filters and both widths with lookup_check.mjs.

## Keep China leads and search codes separate

Read [China sourcing](../china.html). Use `search_keys.py` through `listing.py` for exact manufacturer codes still lacking China listings. Match the manufacturer and package on every search result. Do not count a search code as availability. Confirm R440 against its part and selection record. Keep unapproved study additions outside the count.

Use [the U7 change](../china.html#u7) and [two resistor comparisons](../aux.html#china). Keep the old ST pack and both proposed feed substitutions outside the active quantity. Check TI C2865072 and keep the quote fields blank. Only the recorded previous empty sheet can accept the U7 row migration. Preserve completed and altered sheets.

Use [the speaker supply lead](../speaker-fit.html#supply). Source the driver in China. Use the single Speaker hardware group for the gasket, removable adapter, fasteners, terminations and lead. Rebuild unresolved and China groups from `scope.py`. Use 272 quote lines after adding both cathode assemblies in one group.

Apply the C29 and C30 correction in [the one-unit list](../one.html). Check 586 uses and 673 pieces. Eight Yageo 220 kΩ parts use one ten-piece pack if available. Keep quotes and purchase approval blank.
