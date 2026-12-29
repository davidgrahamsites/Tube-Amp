# Read the capacitor seals

## Inputs

[seal_inputs.py](seal_inputs.py) binds the project paths and SHA-256 records for B1 and the Power review. It verifies the [case selection](../../can-parts/sources.json) and [part list](../../evidence/b1-positions.csv). Use the project ARM Python, pinned LoopViz source and KiCad 10.0.6.

## Process

Run from this folder. Run one low-priority task at a time.

```sh
export CURRENT="$HOME/Library/Caches/RenegadeEngineering/current"
export PYTHONPATH="$CURRENT/loopviz/src"
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1 NUMEXPR_MAX_THREADS=1 PYTHONDONTWRITEBYTECODE=1
nice -n 18 "$CURRENT/thermal313/bin/python3" -B seal_check.py
```

[seal_check.py](seal_check.py) checks the saved evidence by default. Add `--record` only when regenerating these local records. [seal_kicad.py](seal_kicad.py) runs with the bundled KiCad Python against disposable copies. It reads the native front and back copper and mask polygons. It never saves the board.

[seal_copper.py](seal_copper.py) clips the independent tracks, pads, vias and fills to each maximum case circle. It excludes the two terminal lands when totaling extra copper. A same-layer union prevents double counting where traces cross their own fills. [seal_diagram.py](seal_diagram.py) draws the openings and selected buried copper from the two checked sources.

## Outputs

Read the [evidence map](../evidence/CONTEXT.md). The factory checks the input hashes before and after loading. The native process must exit successfully. It records any wxApp startup notice separately. Both project copies are deleted at context exit.

## Human check

Verify the maximum case and terminal shape against the exact manufacturer drawing. Inspect the mask openings on both faces. Locate the nearest foreign route near C29. Keep the nominal flat-face detour separate from physical insulation approval.
