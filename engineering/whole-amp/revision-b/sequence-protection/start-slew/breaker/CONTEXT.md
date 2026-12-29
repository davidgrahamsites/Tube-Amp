# T06 series cutoff

**FB-501 and FB-502.** Read the [leakage comparison](leakage/CONTEXT.md), [third cutoff](reserve/CONTEXT.md) and [paired control paths](../supervisor/duplex/CONTEXT.md) after this baseline.

The T06 power reviewer owns this private fault model. Read [the engineering report](index.html) for the decision. Keep both boards and the operating hold unchanged.

## Inputs

Use the [split primary receiver](../independent/expiry/CONTEXT.md), [supervisor timing](../supervisor/CONTEXT.md) and [cold supply model](../CONTEXT.md). Use the same private US1M file and local ngspice runtime as the archived replay.

## Process

- [auxiliary.py](auxiliary.py) owns the additional series switch. [paired.py](paired.py) connects the two receivers. [measure.py](measure.py) reads currents and the initial charge.
- [cases.py](cases.py) preserves the original failures. [matrix.py](matrix.py) combines receiver faults. [exercise.py](exercise.py) enables the current vetoes. [return_path.py](return_path.py) adds the discharge branches. [qualify.py](qualify.py) times the full feed.
- [arm.py](arm.py) varies the turn-on slope. [lock.py](lock.py) interrupts the driver. [mains.py](mains.py) replays cold power. [installed.py](installed.py) uses both receivers and puts the discharge path on the load side of the zero-volt current meter.
- [budget.py](budget.py) checks power and charge. [review.py](review.py) checks the accepted records, rejected controls and source hashes.

Run these commands from this folder. Use the local engineering Python with NumPy. Run the first two lines for routine verification. The other commands replay the individual groups without rewriting evidence.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -B review.py
for i in 0 1 2; do python3 -B cases.py "$i" --check || exit 1; done
for i in 0 1; do python3 -B matrix.py "$i" --check || exit 1; done
for script in exercise return_path qualify arm lock; do python3 -B "$script.py" --check || exit 1; done
for n in 0 8; do python3 -B mains.py 132 "$n" 14 --check || exit 1; done
for v in 108 132 198 242; do
  python3 -B mains.py "$v" 10 14 --check || exit 1
  python3 -B installed.py "$v" --check || exit 1
done
```

## Outputs

Keep [the current evidence](evidence/CONTEXT.md) separate. Replace a changed group with --save after review. Run review.py --save last. Do not count an expected failure as a passed circuit.

## Human check

Compare the 10, 60, 80 and 90 µs rows. Check the empty rail, one return open and a shorted switch. Check the full feed after the main channel has stopped. Read the voltage, power and shared-fault limits before using the results.
