# Check one preamp regulator load change

The winding reviewer owns this numerical trial. Keep both protection loads and the original 21 kΩ bias setting. No board, firmware, part list or control changes enter the project.

## Inputs

Use the [preamp contract](../../preamp.html), [rating circuit](../../power/rating_source.py), [original 132 V record](../../evidence/combined-offCguard-132.json), [original repeated commands](../index.html), [China sourcing decision](../../../../../brain/records/DEC-023-china-sourcing.md) and [voltage limits](../../../../component-selection/heater-divider-rating/detector-contract.json). Start with the [decision and sources](index.html).

## Process

[divider.py](divider.py) makes two substitutions in a private warm deck. Keep the input signal, shunt, guard, cutoff, bias control and load unchanged for the steady comparison.

- [china.py](china.py) validates the saved mainland offers. The optional public catalog capture is separate from offline checks. Keep the first dated record. Do not place an order.
- [paper.py](paper.py) runs the [rail](rails.py), [chip](stack.py), [wirewound](widebody.py), [bias](conditions.py) and [discharge](discharge.py) calculations. [nodes.py](nodes.py) independently solves the chip network. [arrays.py](arrays.py) compares other upper paths without changing the effective setpoint.
- [regulator.py](regulator.py) adapts the existing CB-355 operating-point fixtures. [dc_checks.py](dc_checks.py) compares regulator current before and after the two programming changes. [bleed_option.py](bleed_option.py) screens a separate 1.16 MΩ load without changing the rating deck.
- [steady.py](steady.py) uses the existing warm rating deck. [steady_meter.py](steady_meter.py) separately checks the opening detector. [pair.py](pair.py) compares the rating results. [choice_math.py](choice_math.py) estimates the request length. [direct.py](direct.py) and [train_math.py](../train_math.py) carry state through three requests. [first_ms.py](first_ms.py) replays the separate cold-start circuits.

Use Python with assertions. Keep numerical libraries on one thread.

```sh
set -e
base="$HOME/Library/Caches/RenegadeEngineering/current"
py="$base/thermal313/bin/python3"
model="$base/model"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
nice -n 18 "$py" -B paper.py --check
nice -n 18 "$py" -B arrays.py --check
nice -n 18 "$py" -B bleed_option.py
nice -n 18 "$py" -B dc_checks.py --check
nice -n 18 "$py" -B steady.py "$model" --check 128 256
nice -n 18 "$py" -B pair.py "$model" --check
nice -n 18 "$py" -B choice_math.py --check
nice -n 18 "$py" -B first_ms.py "$model" abrupt ramp late absent --check
nice -n 18 "$py" -B direct.py "$model" short --check
```

Run the following long commands individually to repeat the native calculations. Use the same private cache and local ngspice library. The direct run requires a passing rating at both step sizes. A mismatch keeps the existing result.

```sh
nice -n 18 "$py" -B dc_checks.py
nice -n 18 "$py" -B steady.py "$model" 128 256
nice -n 18 "$py" -B pair.py "$model"
nice -n 18 "$py" -B choice_math.py
nice -n 18 "$py" -B direct.py "$model" short
nice -n 18 "$py" -B first_ms.py "$model" abrupt ramp late absent
```

## Outputs

Keep model receipts and the dated catalog readings in [evidence](evidence/CONTEXT.md). Treat the physical wirewound option and the extra upper paths as separate estimates. Claims and project holds remain in the [HTML comparison](index.html).

## Human check

Check the old and trial voltages at both tolerance extremes. Compare the minimum regulator current, upper-short voltage and R17 open case. Check the 25 W result independently of the opening margin. Verify the actual mounted parts, unloaded and loaded behavior, shutdown and insulation before adoption. No operation or release follows from this work.
