# Build the copper trial

## Inputs

Read the [plug trial factory](../../mating/factory/CONTEXT.md), [plug trial checks](../../mating/evidence/checks.json), [B1 copper models](../../current/CONTEXT.md) and [spacing screen](../../mating/evidence/alternative.json). Use the project ARM Python and pinned LoopViz checkout. KiCad 10.0.6 supplies its own Python for native reloads.

## Process

The layout owner maintains [spread_plan.py](spread_plan.py) for the five net changes. [spread_build.py](spread_build.py) stages an empty project, applies the frozen J1109 patch, applies only the new tracks and runs ERC, refill, DRC and parity. [spread_native.py](spread_native.py) reopens the saved board. The checked geometry must preserve every footprint and via.

Use the commands below from this folder. Run one task at a time. The native board exists only during the build context. Use the same checked board for the following readers.

```sh
export CURRENT="$HOME/Library/Caches/RenegadeEngineering/current"
export ENGINE="$CURRENT/thermal313/bin/python3"
export PYTHONPATH="$CURRENT/loopviz/src"
export PYTHONDONTWRITEBYTECODE=1
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1 NUMEXPR_MAX_THREADS=1
nice -n 18 "$ENGINE" -B spread_verify.py
nice -n 18 "$ENGINE" -B spread_voltage.py
nice -n 18 "$ENGINE" -B - <<'PY'
import spread_build as trial
import subprocess, sys
with trial.build(False) as (board, receipt):
    for reader in ("spread_insulation.py", "spread_faces.py", "spread_routes.py", "spread_legs.py"):
        subprocess.run([sys.executable, "-B", reader, "--checked-board", str(board)], check=True)
PY
```

- [spread_insulation.py](spread_insulation.py) checks pad, slot, perimeter and track gaps. It compares adjacent filled areas after verifying unchanged plane identities in the thermal transfer.
- [spread_faces.py](spread_faces.py) and [spread_routes.py](spread_routes.py) draw only the selected features. [spread_voltage.py](spread_voltage.py) bounds the rectifier voltage from matched circuit statistics.
- [spread_transfer.py](spread_transfer.py) compares all 115 copper digests. It recalculates five nets with [the tested B1 adapters](../../current/adapter.py). It preserves the signed B_RAW and B_RECT maps. There is no full-plane solve in this factory.
- [spread_verify.py](spread_verify.py) checks provenance, endpoints, conserved energy and the unchanged bases. [spread_legs.py](spread_legs.py) compares the rectifier copper on 0.10 and 0.075 mm grids.

For a deliberate rebuild, use `trial.build(True)` in that block. Run `spread_transfer.py` first in the same loop. Add `--record` to each reader. Then run `spread_voltage.py --record` and `spread_verify.py`. Keep the current evidence fixed while the heat study uses it.

## Outputs

Keep the [incremental patch and records](../evidence/CONTEXT.md). The [thermal integration](../../heat/spread_stack.py) reads the checked board through `spread_build.build(False)`. The stage is private. Do not use a temporary project outside its context.

## Human check

Check the two lead forms, the ground clearance under both face tracks and the heat comparison. Inspect solder wetting at both plated holes on each enlarged junction. Keep the active boards unchanged.
