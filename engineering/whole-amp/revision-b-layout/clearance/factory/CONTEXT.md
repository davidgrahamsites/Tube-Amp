# Reproduce Power insulation and return checks

## Inputs

Use the [frozen spread factory](../../spread/factory/CONTEXT.md), the [plug factory](../../mating/factory/CONTEXT.md) and the [B1 current adapter](../../current/CONTEXT.md). Use the project ARM environment and its pinned LoopViz checkout. The tested KiCad version is 10.0.6. Keep all earlier files read-only.

## Process

Run from this folder. Use one low-priority job at a time. Keep the environment below for each step.

```sh
export CURRENT="$HOME/Library/Caches/RenegadeEngineering/current"
export ENGINE="$CURRENT/thermal313/bin/python3"
export PYTHONPATH="$CURRENT/loopviz/src"
export PYTHONDONTWRITEBYTECODE=1
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1 NUMEXPR_MAX_THREADS=1
nice -n 18 "$ENGINE" -B hv_verify.py
```

[hv_replay.py](hv_replay.py) checks the stored work. The normal replay makes two temporary KiCad projects. It recalculates the three small nets and uses the recorded ground solution. Neither project survives the replay.

```sh
nice -n 18 "$ENGINE" -B hv_replay.py
```

Reserve a separate memory lane before a full reproduction of the large solve. Use this command in place of the normal replay. The guard requires at least 50% indicated free memory on the 32 GiB host. It stops below 20%, at 14 GiB sampled process family memory, or above 128 MiB of added swap. The preferred peak is 10 GiB. The guard checks the worker process group and descendants every second.

```sh
nice -n 18 "$ENGINE" -B hv_replay.py --repeat-guarded-ground
```

### Geometry

- [hv_source.py](hv_source.py) binds the checked source. [hv_plan.py](hv_plan.py) owns the changed trace coordinates and pour limits.
- [hv_build.py](hv_build.py) applies the three incremental patches in order. It invokes strict schematic and board checks. [hv_native.py](hv_native.py) reopens the saved board in KiCad’s Python. Read the result inside `with hv_build.build(False) as (board,receipt)`.
- [hv_inventory.py](hv_inventory.py) identifies adjacent projections. [hv_options.py](hv_options.py) screens other B_RECT layouts separately.
- [hv_inspect.py](hv_inspect.py) compares the two checked boards. [hv_interlayer.py](hv_interlayer.py) tests spacing and projections. [hv_ground.py](hv_ground.py) checks the remaining ground fill and the former current path.
- [hv_coupling.py](hv_coupling.py) tests both projection directions. [hv_drawing.py](hv_drawing.py) renders the actual filled polygons.

### Loss and transfer

- [hv_losses.py](hv_losses.py) calculates HV_A, B_RAW and B_PRE. It recreates both signed maps from the prior terminal order.
- [hv_guard.py](hv_guard.py) supervises [hv_plane.py](hv_plane.py). The guard accepts only a checked board under the private cache. It calls the pinned full-plane solver once. Use `--check` for a dry test.
- [hv_neck.py](hv_neck.py) renders the ground loss change. [hv_returns.py](hv_returns.py) compares the two calculated ground maps and local loss totals. [hv_transfer.py](hv_transfer.py) assembles the thermal input set. [hv_verify.py](hv_verify.py) checks identities, endpoints, energy sums and the unchanged controls without solving.

## Outputs

Use the [evidence index](../evidence/CONTEXT.md). The thermal adapter reads `hv_build.OUT`, `hv_build.CHECK`, `hv_build.GEO` and the temporary board. The geometry stamp must equal the reloaded PCB hash. Keep the active B1 evidence and all earlier thermal inputs fixed.

## Human check

Match the J1107.1 to C29.2 ground return to the schematic. Check the J1106.3 to C29.1 feed separately. Inspect the filled islands and the true mated hardware. A successful design rule check leaves the laminate and heating decisions open.

