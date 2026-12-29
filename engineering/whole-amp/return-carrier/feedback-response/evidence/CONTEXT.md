# T05-K response data

## Inputs

Use the [parent scripts](../CONTEXT.md), the sealed H and K board records and the matched TI model.
The files here record simulated values. They contain no measurements.

## Process

Run the parent checks first. For an intentional calculation change, use `--save`
in place of `--check` on the affected simulation scripts. Build both rail tables before
running `crosscheck.py`. Update `bind.py --save` and `plot.py --save` last. Recheck the full set.
Keep one current file for each job.

## Outputs

| Record | Owner and use |
|---|---|
| baseline.json | baseline.py records eight H controls |
| search.json | search.py screens 28 candidate networks |
| pairs.json | pairs.py compares the 220 Ω and 267 Ω alternatives |
| low.json and high.json | matrix.py records 36 cases at each pair of rails |
| noise.json | noise.py compares the two feedback resistors in eight states |
| crosscheck.json | crosscheck.py saves negative H controls, finer checks and four traces |
| binding.json | bind.py ties the stored calculations to the routed board and input hashes |
| response.svg | plot.py draws the signed positive H and K steps from crosscheck.json |

## Human check

Check the K board hash and 72 distinct circuit hashes in binding.json. Match the scales
in each rail table with R219, R220 and C148 in that order. Compare the four plotted
traces with crosscheck.json. Keep nominal peaks separate from the part limits.
