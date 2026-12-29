# T06 high-line startup

Integration owns the numerical adapter and its verification. This module keeps the electrical design and all previous trials intact.

## Inputs
Read [the earlier cold start](../boot.py), [the previous stops](../evidence/incomplete.json), [the operating limits](../verify.py) and [the current study](../index.html#starts). Use the project ngspice library with Python 3.13 and NumPy.

## Process
Use local_ports.py for one change of voltage reference. Use simulate.py to run a full 14 s startup and return voltages to the original instruments. Run compare.py to check measurements, case identity and reference changes. Keep rejected solver stops separate.

## Outputs
Keep the digest, comparisons and trace samples under evidence. Keep the human report in index.html. Do not modify any upstream trial.

## Human check
Trace current from the input to PRE and the 48,890 Ω return to original ground. Check all four sample windows, the 14 s endpoint and the stress ranges before interpreting the result. Do not treat simulation as hardware qualification.

## Interfaces
Use highline_cases.py to regenerate the 24 circuit inputs. Use highline_limits.py to check pulse and startup limits. Use cross.py for the unmodified circuit and winding.py to change only the L1 resistance. Run the [longer pulse train](train/CONTEXT.md) separately.
