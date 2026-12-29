# Return control evidence

**Inputs** — Frozen local supplier listings and prior source hashes in results.json. The first feed-control.csv and results.json hashes are fixed in ../options.py.

**Process** — Recompute without equipment or board access beyond existing files. Use ../study.py for the first five products, ../options.py for the three fault choices, and ../pin_reader.py for the two-timer connection tables. Checks compare every generated field.

**Outputs** — feed-control.csv is the first timing failure reference. Use feed-two.csv, parts-two.csv, fault.json, two-timer.json, interconnect.csv, positions.csv and changes.csv for the recommended desk case. Suffix one means one 1 µF timer. Suffix three means three 300 nF timers. Timing traces give model events. Verification is computational only. The offers are mainland display records, without an order, quote, payment or delivery confirmation.

**Human check** — Trace thin-bound-low-424-C20-stress-equal at J2 14.5 V and 0.9 V D1 loss. The right-off total for the two-timer case is 94.971025 mA. Trace each timing capacitor to pin 4 on its own supervisor. Confirm U25.1 reaches U27.13 and affects MR_S. The changes file includes a retained NC label and one equivalent 43.2 kΩ spelling. Read it as a comparison, not a change count.
