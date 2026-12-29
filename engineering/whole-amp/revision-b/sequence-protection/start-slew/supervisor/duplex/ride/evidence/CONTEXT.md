# Rapid loss receipt

## Inputs and process

The [local checker](../check.py) replays the original two failed resets, independent edge tests, power reservoirs, commands and the previous feed model. Run from the [parent folder](../CONTEXT.md).

## Outputs

[ride.json](ride.json) contains hashes, times, edge controls, voltage windows and feed results.

## Human check

Confirm both original misses. Verify that the 5.25 V falls need held logic even after adding fast clear.

## FB-511 power

[power.json](power.json) contains six control supply states and three branch ratings. Replay [power.py](../power.py) per the [parent contract](../CONTEXT.md). Compare the guard input at +1% and +5% resistor error. Keep the third drive estimate separate.
