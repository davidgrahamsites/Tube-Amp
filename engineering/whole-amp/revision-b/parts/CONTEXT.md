# Part decisions and quantities

Owner: Component selection. Review each original location once.

## Inputs
Read the native position receipt, dated part check and selected offers. Use positions.json for exceptions. Use changes.json for added groups.

## Process
Run inventory.py from this folder or the project root. Validate each identity and link. Keep supplier lot size separate from fitted quantity. Preserve original board files.

## Outputs
Read ../evidence/positions.json and ../evidence/positions.csv. Each approved quantity must remain zero during this study.

## Human check
Check R342, R909, the twenty-four heater resistors, four K3 return resistors and the unpopulated C505. Compare every package to the development drawings.

Run report.py for the reader and check_published.py for the original buyer guide. Use the approved column for purchasing authority. Read the 200 earlier selections as inventory evidence only.

FB-487. Keep the original R909, R910 and R911 records for comparison. Use the [revised return grade](../parts.html#return-grade) for the next model. The earlier 25 ppm/°C codes are excluded. No order is approved.
