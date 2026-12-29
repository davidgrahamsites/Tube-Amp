# Power board spacing around the C12 backup

## Owner and scope

Read Power and Control geometry only. The early-feed owner retains all board changes, system checks, release decisions and heat calculations. The [discharge study](../../revision-b/early-discharge/index.html#compact) owns the resistor and current limits. This folder records the change in spacing and the unresolved mechanical assumptions.

## Inputs

- Compare the [discharge parent](../discharge-review/power/PowerControl_B.kicad_pcb) and the [revised board](../early-review/power/PowerControl_B.kicad_pcb), their project rules, stack dimensions and saved copper fills. Check the [source identities](../early-feed/evidence/identity.json).
- Keep the [first three-part trial](../early-feed/evidence/three-path.json) and the [failed first slot route](../early-feed/evidence/slot-route.json) as separate controls. [R17](../early-feed/pitch.py), [the first string](../early-feed/branch.py) and [the revised mounts](../early-feed/mount.py) explain the placement change.
- Apply the [spacing table](../../revision-b/rules/spacing.py). Use the [mounting positions](../evidence/b1-positions.csv) and [tray section](../fit.html) for planning only.

## Process

`panel.py` reads boards with the LoopViz parser. `distances.py` compares local conductors, slot edges and six mounting holes. `slot_plan.py` bounds surface paths around two through slots. `front.py` compares local top-side bodies and courtyards. `overlap.py` compares visible projected areas across the full board. `measure.py` checks the input hash before accepting each geometry record. `draw.py` makes only the plan view. `limits.py` computes tolerance examples and binds inputs and scripts to their hashes.

Run these checks from this folder. No KiCad or solver run is needed.

```sh
C="$HOME/Library/Caches/RenegadeEngineering/current"
P="$C/thermal313/bin/python3"
export PYTHONPATH="$C/loopviz/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
nice -n 18 "$P" -B measure.py parent guard
nice -n 18 "$P" -B draw.py
nice -n 18 "$P" -B limits.py
nice -n 18 "$P" -B test_space.py
```

The default checks compare the first trial with its archived board hash and independently check the original failed distances. `measure.py first` also replays that trial if the exact temporary board remains available in the external trial-Early cache. Do not replace it with the revised board. The optional `--write` flag replaces a generated record in this module only.

## Outputs

Read [the spacing review](index.html) and [dimensioned plan](guard.svg). Keep `parent.json`, `first.json`, `guard.json` and `limits.json` as the four small evidence records. The latest stage passes the drawing checks only. Retain all sourcing, fabrication, assembly, connection and power holds.

## Human check

Trace R551.2 toward R521.2 around the right end of the first slot. Check the H4 mounting envelope and both sides of the B_EARLY corridor. Compare the B_PRE and HREF crossing on separate layers. Verify actual slot dimensions, lead separation, mounting height, thermal limits and insulation before release.
