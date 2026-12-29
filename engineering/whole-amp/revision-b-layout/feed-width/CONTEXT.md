# BRK_OUT copper correction

The Power layout owner maintains this isolated trial. The integration owner combines the new routing with current board proposals and handles the full heat, ground and transfer checks. Keep the preceding design unchanged. No fabrication or assembly release follows from this check.

## Inputs
Use [the Power fit proposal](../power-fit-review/CONTEXT.md) with [its locked hashes](../power-fit/evidence/project.json). Check the failed [breaker result](../installed-heat/evidence/breaker.json) and [branch definitions](../evidence/power-branches.json). Use the project versions of KiCad, LoopViz and Python.

## Process
Use [width.py](width.py) to build in an empty, private `.feedwidth-*` sibling. Its `reroute(text)` function accepts only native text from the signed proposal. Its `refill(cli, board)` function refills zones and runs all board checks on the temporary copy. [screen.py](screen.py) checks every copper signature. It then solves seven branches at both specified grids. [drawing.py](drawing.py) draws the two route centerlines and the proposed copper widths. [confirm.py](confirm.py) independently checks each power, voltage and resistance calculation. It rejects four damaged records.

Run from this folder.

```sh
C="$HOME/Library/Caches/RenegadeEngineering/current"
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
X="$C/thermal313/bin/python3"
export PYTHONPATH="$C/loopviz/src"
nice -n 13 "$X" -B screen.py "$K" --check
"$X" -B drawing.py --check
"$X" -B confirm.py
```

Use `--write` only to replace the matching receipt or drawing after reviewing changed inputs. Each temporary project is removed when the command exits. Keep the original 25 mΩ limit. The trial seeks a maximum of 22 mΩ on each group.

## Outputs
Read [the report](index.html), [the drawing](feed.svg) and [the receipt](evidence/screen.json). Rebuild this proposal from the factory. Keep no extra copy of the complete native project here.

## Human check
Compare the proposed board digest with the assembled Power board. Locate the original via at X 329.50 and Y 58.75 mm. Check that In3 now leaves that via directly for R803 pin 1. Verify the separate In5 branch to C221 pin 1. Hold purchase, fabrication, assembly, connection and operation.
