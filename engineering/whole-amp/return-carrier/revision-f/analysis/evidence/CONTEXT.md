# T05-F calculation records

## Inputs
Read the native F data, solver settings, named terminal order and hashes.

## Process
Keep signal, breakout, plane, window and temperature records distinct. Check residuals and current conservation before accepting each result.

## Outputs
Keep compact response data and board results. Retain full grids and per-cell arrays only in the external cache.

## Human check
Compare the tested net names with J7, C10, C11, R18 and R19 on the schematic. Do not carry a nominal response into a sudden-loss case.
