# T05-K reference response

## Inputs

Use the sealed T05-K circuit and copper in [revision-k](../revision-k/CONTEXT.md).
Compare with [the routed H model](../feedback-recheck/CONTEXT.md).
Keep the H rails, source, parasitics and load set. Use the same hash-checked
TI TLV9152 Rev. B library, NumPy and KiCad's shared ngspice. Keep hardware on hold.

## Process

Run in this folder. Keep Python assertions enabled. Check stored data offline first.

```sh
/usr/bin/python3 -B bind.py --check
/usr/bin/python3 -B test_response.py
/usr/bin/python3 -B plot.py --check
```

Use these commands to repeat the simulations. Run one line at a time.
The fixture downloads the TI library into memory. To use a local copy for
the first seven commands, add `--model PATH` for the same extracted TI library.
The final command uses the TI download and checks K directly.

```sh
/usr/bin/python3 -B baseline.py --check
/usr/bin/python3 -B search.py --check
/usr/bin/python3 -B pairs.py --check
/usr/bin/python3 -B matrix.py low --check
/usr/bin/python3 -B matrix.py high --check
/usr/bin/python3 -B noise.py --check
/usr/bin/python3 -B crosscheck.py --check
/usr/bin/python3 -B native.py
```

- `fixture.py` adapts the H probe for value changes, pin 7 current and feed steps.
- `baseline.py`, `search.py` and `pairs.py` compare the H control and alternatives.
- `matrix.py` owns the signed K steps and the two supply runs. `noise.py` checks only R219 and R220.
- `crosscheck.py` checks signed H controls, numerical resolution and a second loop method.
- `bind.py` verifies input hashes and compares every test circuit with sealed K. `native.py` repeats the loop and bias checks from K.
- `test_response.py` checks the evidence. `plot.py` draws the comparison from stored traces.

## Outputs

Read [the engineering report](index.html). See [the evidence contract](evidence/CONTEXT.md)
for data ownership. Keep files outside this folder unchanged. This comparison cannot release T05.

## Human check

Trace R219 from pin 7 to pin 6. Trace R220 from pin 6 to C148. Verify the K values against
the two linked product records. Compare the highest step at EQMID with both H controls.
Check the lower U1A margin and higher peak current before accepting the trade.
