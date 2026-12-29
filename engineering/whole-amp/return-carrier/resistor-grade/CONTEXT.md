# T05-C resistor grades

This study owns a mainland sourcing and land-pattern decision for R5, with secondary checks on R3, R4 and R6. The carrier owner keeps every native board, model and release decision.

## Inputs

Use the [C intent](../revision-c/evidence/intent.json), [C seal](../revision-c/evidence/seal.json), [native pads](../revision-c/board/T05_Return.kicad_pcb), [current grades](../../revision-b/return-duration/index.html), [sourcing decision](../../../../brain/records/DEC-023-china-sourcing.md) and original manufacturer data.

## Process

Read the pad copper directly. Match the exact order code to the temperature coefficient, value, service limits and land drawing. Separate maker fit from a body-size match and a catalog listing from confirmed supply. Compare the expected resistance shift over a 60 K change.

## Outputs

See the [report](index.html), [combined receipt](results.json), [source check](check.py) and [new China observations](offers.json). [mount.py](mount.py) owns the native geometry reader and separate hypothetical overlap check. [grades_local.py](grades_local.py) owns the tolerance and plate arithmetic. [mainland.py](mainland.py) owns read-only supplier retrieval. [test_grade.py](test_grade.py) checks the retained limits.

Run offline in this directory.

```sh
P=/Users/appleadmin/Library/Caches/RenegadeEngineering/current/thermal313/bin/python3
nice -n 18 "$P" -B mainland.py
nice -n 18 "$P" -B check.py
nice -n 18 "$P" -B test_grade.py
```

Use `mainland.py --refresh` only for a fresh public page sample. Use `check.py --save` only after reviewing input changes. The one-part PTFR option needs a new R5 land pattern. The two-part option also needs a fresh capacitance calculation. The A grade R6 option uses the current PTFR pattern. Leave all existing models and boards intact. Preserve the holds on ordering, assembly, connection and power.

## Human check

Confirm the inside gap and outside span in the maker drawing. Recheck the order-code suffix and the minimum purchase quantity. Reject a value change on the sealed design.
