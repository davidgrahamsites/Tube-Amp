# Rebuild the J1109 trial

## Inputs

Use [layout.json](layout.json) for the frozen seven moves, removed trace indices and replacement copper. Use [dimensions.json](dimensions.json) for mechanical data and labeled trial dimensions. Follow the [B1 project](../../cad/power/CONTEXT.md), [existing routes](../../evidence/power-routing.json), [tray limits](../../fit/trial.json), [power geometry](../../evidence/power-geometry.json) and [current solver](../../current/CONTEXT.md). The factory expects KiCad 10.0.6 in Applications, the project ARM Python 3.13 environment and the pinned LoopViz checkout at revision 61c04922067636a96c713f387f060f115436bafe.

## Process

The connector owner maintains the following interfaces. Run the commands in this folder. Each native run creates a private directory in the Renegade engineering cache and removes it on exit. Keep only the latest evidence. Preserve the frozen trial while downstream studies use its hash.

```sh
export CURRENT="$HOME/Library/Caches/RenegadeEngineering/current"
export PYTHONPATH="$CURRENT/loopviz/src"
export PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export MKL_NUM_THREADS=1 NUMEXPR_MAX_THREADS=1
export ENGINE="$CURRENT/thermal313/bin/python3"
nice -n 18 "$ENGINE" -B replay.py
nice -n 18 "$ENGINE" -B mechanics.py
nice -n 18 "$ENGINE" -B projected.py
nice -n 18 "$ENGINE" -B stress.py
nice -n 18 "$ENGINE" -B options.py
nice -n 18 "$ENGINE" -B verify.py
```

- [work.py](work.py) verifies the active inputs and stages native files. [native.py](native.py) uses KiCad's bundled Python. [inspect_board.py](inspect_board.py) reads the freshly refilled board. [replay.py](replay.py) applies the patch in a second empty project. Use `with replay.build(False) as (board_path, receipt)` for an isolated consumer. The path ends with that context.
- [mechanics.py](mechanics.py) compares the original and trial sweeps. [distances.py](distances.py) checks the center-tap and bleed resistor spacing. [bend.py](bend.py) calculates the wire example. [drawing.py](drawing.py) renders the board view.
- [projected.py](projected.py) projects the changed segments against all other traces. [copper_view.py](copper_view.py) draws the selected paths. [stress.py](stress.py) reads matched terminal voltage statistics. [options.py](options.py) screens a separate In3.Cu route. Use the same order with `--record` to refresh only these three checks.
- [losses.py](losses.py) compares two mesh sizes per selected net and two limited ground windows. [mesh.py](mesh.py) compares the copper on all nets. [thermal.py](thermal.py) assembles the exact trial maps using the existing B1 adapters. [serial.py](serial.py) limits math libraries to one thread and stops the large job on low memory or fresh swap. [verify.py](verify.py) checks output identities, endpoint lists and energy balance.

Recalculate only after a deliberate change. These commands replace this trial's evidence. Run one command at a time. The full return model needs several minutes and several GiB of RAM. Keep other large jobs stopped during it.

```sh
nice -n 18 "$ENGINE" -B replay.py --record
nice -n 18 "$ENGINE" -B mechanics.py --record
nice -n 18 "$ENGINE" -B losses.py --record
nice -n 18 "$ENGINE" -B serial.py --record
nice -n 18 "$ENGINE" -B verify.py
```

## Outputs

Only [evidence](../evidence/CONTEXT.md) receives the patch, checks, geometry, drawings and electrical models. The report is a separate human review. Update its calculations and decisions when inputs change.

## Human check

Check the native exit codes. Verify all controls and the stepped outline stayed fixed. Compare both pole numbers, G2 plug keying, formed leads, real shell offsets and cable motion with the trial assumptions before any integration.

