# Power capacitor bank fit

The Power layout owner maintains this isolated design. The integration owner handles current, heat, transfer paths, the board collection and project records. Keep the current board collection unchanged.

## Inputs

Use the [mated Power project](../mated-review/CONTEXT.md), the [breaker feed receipt](../feed-width/evidence/screen.json), [Power fit allowances](../power-fit/parts.json), the [connector and wire model](../board-fit/power.json), [resistor dimensions](components.json) and the [Panasonic case contract](../../../component-selection/power-film/panasonic-contract.json). Source every part in China. This study makes no part selection.

## Process

- [place.py](place.py) sets the positions. [trace.py](trace.py) sets the electrical routes. [screen.py](screen.py) checks projected pads, tracks, cuts and courtyards before the native solver.
- [trial.py](trial.py) builds a disposable project under a private sibling and runs KiCad 10.0.6. [issue.py](issue.py) runs a second native readback. [readback.py](readback.py) checks every schematic pin, board land and no-connect. [receipts.py](receipts.py) writes the evidence. The original 59 files stay unchanged.
- [cuts.py](cuts.py) checks each contour. [tray.py](tray.py) tests the tray and support disks. [fitting.py](fitting.py) checks maximum bodies, connector sweeps and placement error. [limited.py](limited.py) preserves a reproducible first trial with limited web and plug margins.
- [movement.py](movement.py) exports every moved pad and replaces only the movement table in the hand-edited HTML. [drawing.py](drawing.py) draws the figures from the native board and the physical check. [confirm.py](confirm.py) recomputes the two prefill hashes, independent arithmetic and five rejected records. [reader.cjs](reader.cjs) checks offline rendering at three widths.

Run from this folder. The full KiCad replay is separate from the quick checks.

```sh
C="$HOME/Library/Caches/RenegadeEngineering/current"
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
X="$C/thermal313/bin/python3"
export PYTHONPATH="$C/loopviz/src"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
"$X" -B screen.py --routes
"$X" -B fitting.py --check
"$X" -B movement.py --check
"$X" -B drawing.py --check
"$X" -B confirm.py
node reader.cjs
nice -n 13 "$X" -B issue.py "$K" --check
RENEGADE_FILM_VARIANT=limited nice -n 13 "$X" -B limited.py "$K" --check
```

Keep the generated files together. Use the native issue option only for a missing project. The one-time update option accepts only the original limited case. It replaces its native board only after both native passes and all mechanical checks. The scripts discard private trials after use.

## Outputs

Open the [HTML review](index.html), [native project](../film-review/CONTEXT.md) and [evidence summary](evidence/CONTEXT.md). Keep Main, Reverb and earlier Power candidates intact. The slot check and tray check are calculations. No bench result is claimed.

## Human check

Trace each capacitor lead pair on the drawing. Inspect the case center allowances, actual hole fit, H4 support, J1106 service sequence and J1109 wire travel. Keep fabrication, purchasing, assembly, connection and operation on hold.
