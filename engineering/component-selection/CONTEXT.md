# Exact component selection
One job: choose documented, quantity-one-build parts for the current amplifier revision.

CB-465. The [current parts and purchasing page](current-build/current-parts.html#mainland-order) links the one-amp mainland LCSC import and the [retail pack quantities](current-build/retail-packs.html). Use the drawing comparison to see each fitted position and the pack sheet for minimum lots.

CB-463. The [small audio capacitor review](picofarad-caps/review.html#cb463) checks C2, C9, C15 and C22 against the active Main board, the 25 W audio model, manufacturer drawings and mainland stock. Its [module contract](picofarad-caps/CONTEXT.md) gives the replay command and ownership.
Inputs: whole-amp circuit/fit requirements, coverage.json, candidate-register.json and dated supplier/manufacturer evidence.
Process: evidence dossiers justify selections; coverage.json maps native references to requirements and selected MPNs; build_selected_bom.py produces the selected subset. Old revisions may have different reference values; each change must name its revision. Supplier observations retain their original date.
Outputs: the 600R-1 selected-engineering-bom.csv and summary, the current-build purchase comparison, component dossiers and integration manifests. These are engineering choices, not purchase authorization or a complete order list.
Human check: confirm exact ordered suffix, package, current domestic availability and as-received dimensions before PCB manufacture or assembly.

P057 candidate fit: fc6136-fit-contract.json is the reviewed extraction from CRC approval 26124D02. It is not an adopted footprint. The native-board adapter and rejection evidence live in ../whole-amp/pcb-measured-r/tools/check_fc6136_fit.py and review/fc6136-fit-review.md. Coverage must not conflate CRC candidate dimensions with the native Panasonic package.

P057 sourcing alternative and full-pitch insertion check: [power-film/CONTEXT.md](power-film/CONTEXT.md) owns the read-only comparison with Panasonic EZPV60506MTC. Its dated RS China observation does not select or release either candidate.

Socket requirement: socketing/CONTEXT.md owns the exhaustive IC/tube manifest and qualified-contact gates. Native replacement geometry remains a PCB-module responsibility.

C607 voltage-rated coupling replacement: [reverb-coupling/CONTEXT.md](reverb-coupling/CONTEXT.md) owns exact part sourcing, package integration and preserved connectivity/drill evidence after VAL-061's conditional fault finding.

Rating coverage: check_coverage.py is the canonical source/coverage identity check used by build_selected_bom.py. [rating-coverage/CONTEXT.md](rating-coverage/CONTEXT.md) owns the per-part rating worksheet and bounded checks; it does not select missing parts or qualify all ratings. Its negative controls prevent another omitted integrated reference.

R40. The [bias-feed resistor review](evidence/bias-resistor-screen/r40-review.html#cb435) compares the measured native footprint with continuous and fault-pulse sizing. P104 keeps the original part and the engineering candidates distinct from the selected BOM.

S3. The [CB-456 speaker selector review](../whole-amp/simulation/output-stage-review.html#cb456) maps the 600R-1 switch pins to SCHURTER solder lugs and checks the contact current. P045 and the candidate register retain the sourcing state. Check the incoming switch and assembled harness before part release.

FB-245. Prefer the [mainland LCSC catalog](https://www.szlcsc.com/) for candidate and selected parts. Verify the manufacturer number and package before recording a C-code. Distinguish catalog identity, inventory, minimum purchase and price tier from JLCPCB assembly availability. Retain alternate supply routes for missing parts. Use `build_mainland_cross_reference.py` to join the selected BOM with the public mainland listings. Open the [selected-parts reader](evidence/selected-mainland-bom.html) for the retail stock shortfalls and exact order numbers.

Use [current-build/current-parts.html](current-build/current-parts.html) and its purchase CSV for the active three-board design. The 600R-1 register and its sourcing history remain versioned inputs. Follow the [current parts contract](current-build/CONTEXT.md) to regenerate the corrected circuit quantities.

## Supply in China

Check [DEC-023](../../brain/records/DEC-023-china-sourcing.md) for every part and assembly. Use the [active parts review](../whole-amp/revision-b/one.html). Keep historical offers as dated observations. Check the Chinese supplier, CNY payment method, order quantity and Shanghai delivery. Keep imported brands distinct from overseas sellers.
