# Read preamp cutoff model evidence

The T06 supply reviewer owns these numerical records.

## Inputs

Use [the module contract](../CONTEXT.md) and its linked source circuits.

## Process

Keep delayed controls separate from the normal start. Retain failed integration attempts. Count reruns separately from circuit conditions. No raw solver decks or private models belong here.

## Outputs

- [Isolated](isolated.json) holds cold starts at 550 V. [Retry](retry.json) holds smaller steps and trapezoidal retries. [First order](first-order.json) checks backward Euler integration. [Wire](wire.json) repeats three faults with the diode replaced by a direct connection.
- [Delayed](late.json) and [healthy](healthy.json) cover the first 25 ms after the 7 s command at 132 V. [Full](full.json) extends the healthy case through 14 s.
- [Trip](trip.json) holds a separate charged-fault opening test. [Backup](backup.json) holds the three direct retests with the driver high. [Summary](summary.json) binds the results, scripts and inputs.

## Human check

Check the failed controls and solver status before using the maxima. Check the arithmetic for the 150 µs limit against the original 646 Ω and 45 µF allocation. Keep simulated signals separate from physical test evidence.
