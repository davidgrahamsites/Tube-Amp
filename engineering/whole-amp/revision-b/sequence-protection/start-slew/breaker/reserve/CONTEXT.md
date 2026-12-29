# T06 upstream reserve • FB-501

The reserve reviewer owns this independent third cutoff trial. Keep the prior failure evidence and boards unchanged.

## Inputs

Load ../return_path.py, ../paired.py, ../auxiliary.py and ../arm.py with the established ngspice shared library. Use the electric B1 supply fixture. The two prior stage commands stay high and the previous pickup paths are disabled. The third stage retains an independent local current pickup and a fourth B_PRE divider.

## Process

reserve.py builds the deck with build(p). Use a dictionary with v in volts. The default uses both 10 mΩ shorts and one open discharge string. readings.py owns the port, timing and charge measurements. replay.py defines the matrix. state.py replays the 40 retained decks with additional voltage probes. It requires identical scalar results. The checker compares generated circuits and outcomes.

Run from this folder with NumPy and Python 3.13. These commands replace compact lane data. Inspect changed receipts before using --record.

```sh
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
nice -n 14 python3 -B replay.py 0
nice -n 14 python3 -B replay.py 1
nice -n 14 python3 -B state.py 0
nice -n 14 python3 -B state.py 1
python3 -B audit.py
```

## Outputs

Read index.html and evidence/summary.json. This is a model change only. No board, safety, power capacity or commercial part is approved.

## Human check

Compare the two time steps on the empty and charged starts. Check each current tail at 150 µs. Inspect both the failed permit and the weak current controls. Confirm a slow voltage veto cannot provide the same timing credit as local current detection.
