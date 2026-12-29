# Compare the two 198 kΩ reference feeds

The winding reviewer owns this numerical trial. Do not change the design, operating limits or existing tests. Keep the revised 232 Ω and 48,890 Ω setting pair separate from this additional change.

## Inputs

Use the [setting pair](../program/index.html), [original pass review](../../../../component-selection/heater-divider-rating/series-review.html), [CB-355 cases](../../../simulation/main-supply-review.html#cb355), [preamp startup limits](../../preamp.html), [China sourcing rule](../../../../../brain/records/DEC-023-china-sourcing.md) and [mainland pack study](../../one-list.html).

## Process

[circuit.py](circuit.py) applies the two feed replacements only to temporary models. [stock.py](stock.py) checks the mainland listing, resistor stress and tolerance. [leakage.py](leakage.py) brackets the 5 mA crossing for five fixed conditions. Keep all measurements separate from model data. [paired_bodies.py](paired_bodies.py) checks the separate parallel option. Keep the first dated catalog receipts. The catalog capture is optional and runs separately from all offline checks.

- [feed_point.py](feed_point.py) checks both reference currents against the device models. [screen.py](screen.py) uses the [existing DC fixtures](../program/dc_checks.py). [faults.py](faults.py) keeps broken-string and one-part parallel faults separate.
- [feed_fixture.py](feed_fixture.py) applies a local circuit change. [feed_rating.py](feed_rating.py) reuses the [warm rating](../program/steady.py). [repeated.py](repeated.py) reuses the [three-event trial](../program/direct.py). The reference check and both ratings must pass before the last repeated test. [cold.py](cold.py) uses the same four cold starts after the feed change.
- [command_edges.py](../command_edges.py) distinguishes a command timestamp from the first sample above baseline. The original saved-file checks still apply.

Run the short checks in this folder. Use Python with assertions and one numerical thread.

```sh
set -e
base="$HOME/Library/Caches/RenegadeEngineering/current"
py="$base/thermal313/bin/python3"
model="$base/model"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
nice -n 18 "$py" -B stock.py
nice -n 18 "$py" -B paired_bodies.py
nice -n 18 "$py" -B leakage.py --check
nice -n 18 "$py" -B screen.py --preview
nice -n 18 "$py" -B faults.py --preview
nice -n 18 "$py" -B feed_rating.py "$model" --preview
nice -n 18 "$py" -B repeated.py "$model" --preview
nice -n 18 "$py" -B cold.py "$model" --preview
```

Reproduce the longer calculations one at a time with the same model cache and local ngspice library.

```sh
nice -n 18 "$py" -B leakage.py
nice -n 18 "$py" -B screen.py
nice -n 18 "$py" -B faults.py
nice -n 18 "$py" -B feed_rating.py "$model"
nice -n 18 "$py" -B repeated.py "$model"
nice -n 18 "$py" -B cold.py "$model"
```

## Outputs

Read the [comparison](index.html). Keep numerical receipts in [evidence](evidence/CONTEXT.md).

## Human check

Check the 550 V shorted pass case and 320 V load case first. Verify both shunt reference currents, each gate voltage, the regulator current and the winding openings. Treat a broken connection, local temperature, startup and actual timing as separate holds. No operation is authorized.
