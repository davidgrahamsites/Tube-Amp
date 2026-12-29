# Task PH-001 — PCB-side plug harness and placement review

Input revision: workspace on 2026-11-22; exact input CSV copied by value into proposed schedule. User feedback FB089/FB090 supersedes FB088; FB087 is captured by integration.
Owner: panel-harness worker; integration adopts changes.
Dependencies: mechanical panel position, exact Alpha terminal drawing/sample, native circuit voltage review and board connector integration.
Output contract: one proposed harness per panel pot, preserving all three electrical terminals and block ownership; exact connector candidates; explicit uncertainty.
Method/factory: read the canonical terminal CSV, group by reference, generate one schedule row per reference without changing nets; cross-check manufacturer connector attributes; record low-quantity supplier observations separately from released procurement facts.
Automated operations: CSV consistency and completeness check; scoped ICM check.
Human evidence: pot sample and insulated lug-joint dry-fit; pin-number/CW mapping; latch/insulation and rear-panel service test; qualified crimp pull test; populated chassis clearance check.
Done for this bounded task: researched proposal and holds recorded. Not equivalent to a fabricated, routed, tested or released assembly.
Effort: bounded parallel research; no purchases, UI operation, shared ledger edits or CAD edits.

## Verification receipt

2026-11-22: CSV consistency check passed: ten harness rows, all thirty terminal nets preserved against the input CSV, nine Main controls and one Reverb control. Physical cavity mapping is not verified by this check. Scoped `icm_check.py . engineering/panel-harness` returned `ICM CHECK: clean`. No CAD, simulation, crimp, dielectric, temperature or physical-fit test was run by this bounded research task.
