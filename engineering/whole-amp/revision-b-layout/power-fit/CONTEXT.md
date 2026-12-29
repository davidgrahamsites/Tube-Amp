# Power and Control fit correction

The Power layout owner maintains this correction and its evidence. The integration owner maintains the board collection, current paths, thermal studies, catalog and design journal.

## Inputs

Start with the [project receipt](../board-set/evidence/project.json), the [signed Power board](../boards-review/power/PowerControl_B.kicad_pro), the [Power geometry](../board-heat/evidence/power-geometry.json), the [plug study](../board-fit/power.html) and [maker dimensions](parts.json). Keep the original board and its shared libraries unchanged. Read the [new proposal](index.html) before using a result. All part sources must supply China.

## Process

Use KiCad 10.0.6 and the engineering environment. Run the checks from this folder. The commands below make a private replay and leave the existing proposal untouched.

```sh
C="$HOME/Library/Caches/RenegadeEngineering/current"
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
X="$C/thermal313/bin/python3"
export PYTHONPATH="$C/loopviz/src"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
nice -n 10 "$X" -B issue.py "$K" --check
"$X" -B mechanical.py --check
"$X" -B movement.py --check
"$X" -B outline.py --check
"$X" -B page.py "$K" --check
node reader.cjs
```

- [fit_native.py](fit_native.py) verifies the signed inventory and handles KiCad objects. [fit.py](fit.py) owns the SQP10 outline, lead spacing, placement and pin marks.
- [route.py](route.py) owns plate, bias and logic feed tracks. [mating_fit.py](mating_fit.py) owns the two JST VH moves, the four associated resistor positions and their tracks.
- [pincheck.py](pincheck.py) compares XML nets and physical pads. [issue.py](issue.py) builds in a temporary sibling. It refuses to overwrite existing work. Use its `--issue` option only to build a missing proposal from the signed sources. Keep the complete resulting review project together.
- [mechanical.py](mechanical.py) uses the existing board-fit adapter. [movement.py](movement.py) compares the original and current coordinates and Panasonic spacing. [outline.py](outline.py) draws projected cases, holes and plugs. Replace owned evidence and images with `--write` only after an approved input change. The [report](index.html) is edited by hand.
- [page.py](page.py) compares page 15 drawn by KiCad with the original. It removes the temporary SVGs after rendering. [reader.cjs](reader.cjs) checks the local HTML offline at three viewport widths. Use a cached Playwright headless shell. The `HEADLESS_SHELL` environment variable can specify its path.
- Use [trial.py](trial.py) for an isolated diagnostic refill. It displays findings and discards the temporary copy. It cannot approve a board.

## Outputs

Use the separate [native Power proposal](../power-fit-review/CONTEXT.md), [review](index.html), [receipts](evidence/CONTEXT.md), [resistor drawing](resistor-fit.svg), [bias drawing](plug-fit.svg) and [film drawing](film-fit.svg). Preserve the existing Main, Power and Reverb designs.

## Human check

Check R803 and R804 against SQP10AJB-8R2. Trace both 56 mm hole pairs. Compare the J1105 isolation slot with the original. Check the projected C26 and C27 gaps against actual plug bodies and lead forms when parts are available. Keep purchasing, fabrication, assembly, connection and operation on hold.
