# Local case records

The return board reviewer keeps these records with [the comparison](../index.html).

## Inputs
Use audio and audio_rows for the two 20 kHz Hertzon models. These use the same four ports and stackup.
Use gain.json and audio-replay.txt for the loaded circuit check. Other field files are earlier diagnostic history.

## Process
Save the pass history and the four-port results for each case. Keep mesh files and scratch copies outside the project.

## Outputs
Use the per-case solver records to reproduce the comparison and review early stops.

## Human check
Check the number of passes and the recorded stop reason. The last mesh alone cannot establish stability.
