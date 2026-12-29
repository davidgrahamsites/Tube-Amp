# Replay Main current records
Owner is the vent-current calculation. Use one serial worker. All examples start in the project root. Use the existing ARM Python environment and the pinned LoopViz checkout. Keep process memory unchanged.

## Inputs
Use ../evidence and ../wider as frozen comparison records. The scripts validate both native boards and the B1 reference. They read the original layout current adapter, ports, branches, ground and heat reader. Use a private directory under the current cache for scratch boards. Keep them outside the project.

## Process
Set a low priority and one numerical thread. Leave Python assertions enabled. This verification reads the saved records. It does not launch a plane solve.

```sh
L=engineering/whole-amp/revision-b-layout
F="$L/vent-current/factory"
T="$HOME/Library/Caches/RenegadeEngineering/current"
P="$T/thermal313/bin/python3"
export PYTHONPATH="$T/loopviz/src:$L/current:$F"
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1 NUMEXPR_MAX_THREADS=1 PYTHONDONTWRITEBYTECODE=1
nice -n 18 "$P" -B "$F/vent_transfer.py"
nice -n 18 "$P" -B "$F/wide_transfer.py"
nice -n 18 "$P" -B "$F/split_check.py"
```

1. Check vent_sources.py and wide_sources.py first. They bind the board, solver and native evidence. Each *geometry.py file checks the stack, all net signatures and actual pad assignments. The two vents use the exact circle centers from KiCad.
2. Run vent_geometry.py, vent_loss.py, wide_geometry.py and wide_loss.py one at a time. Pass `--candidate "$BOARD"` for the corresponding private board. With no board path these files rebuild the native trial in disposable storage. The wide files verify the centered records before running. Use `--check` on either loss script to inspect saved results without solving. vent_ports.py keeps all terminal combinations and reduces the equal R21 and R146 pair.
3. Each *guard.py file requires a private board path. Use `--candidate "$BOARD" --check` for a dry test. Use `--candidate "$BOARD"` alone only for a planned, exclusive full-plane comparison. It starts an isolated *plane.py worker. It samples the process family, swap and pressure every second. Stop if swap grows by more than 128 MiB, pressure free falls below 20%, or resident use reaches 14 GiB. Target less than 10 GiB. Avoid concurrent thermal or ground solves.
4. Each *transfer.py assembles its candidate in a private directory. Each *verify.py checks hashes, terminal order, copper power and reduced coefficients. vent_reader.py runs in a separate interpreter and exercises the thermal weight functions. split_check.py tests all signed physical vectors and the reduced DR_P3 transfer. report_data.py and figures.py own the illustrated comparison.
5. On a fresh build only, use `--record` in the same sequence for geometry, loss, guarded return and transfer. Finish centered before wide. Record split_check.py after both. A guarded record needs an empty plane and run slot. Never replace frozen inputs with unverified results.

## Outputs
Each candidate owns a manifest, six thermal input files, terminal maps, branch records, geometry signatures, ground receipt and separate loss checks. The diagram factory produces only illustrations from the recorded geometry and current maps. No source board is written.

## Human check
Read both guard logs and verify zero exit status. Check 88 paths and 7 assigned multiport groups for each board. Confirm the 72-row DR_P3 basis maps to one current without changing total power. Inspect the visual comparison in ../index.html.
