# Distortion and compression at 1 kHz

Luna owns this limited comparison. The [Revision B output study](../envelope.html#rating) retains authority for the protected model. This module keeps the 8 Ω resistor and fixed 4 Ω feedback tap. It has no hardware interface.

## Inputs

Read [the six-check request](../../../../brain/feedback/events.json) at FB-460, [the source review](../../../circuit-workflow/rosenberg.html#course) and [the warm run](../evidence/combined-offCguard-198.json). Use Python 3, NumPy, the installed KiCad command line, its ngspice library and the same private files as [the warm model builder](../power/rebuild_warm.py). Retain the model license terms. Leave the manufacturer files in the local cache.

## Process

Use a new empty scratch folder outside this project. Use the same folder through step 4. Run the commands from this module with Python assertions enabled. Set the shell variable work to the scratch path first.

1. Run `python3 -B run.py "$work"` to verify the source and calculate the 50 fixed transients.
2. Run `python3 -B refine.py "$work"` to check five more inputs at two step sizes. Adjust Drive twice at most to match the 2 mV Clean case to 1 mW.
3. Run `python3 -B assemble.py "$work"` to read the completed files and write the two tables and calculation record.
4. Run `python3 -B reader.py` to build the [reading copy](index.html).
5. Run `python3 -B verify.py` to cross-check its data.
6. Remove only this run’s temporary work folder after verification.

The [circuit adapter](rated_signal.py) retains the tube signal stages. The [solver adapter](capture.py) receives the signed parent model. [The schedule](schedule.py) sets each input and stop time. [The analyzer](metrics.py) owns the sampled quantities, limits and crossings. The reader uses the record without running the model.

## Outputs

Keep the [evidence](evidence/CONTEXT.md) and report together. Never overwrite the earlier warm run, native design or component selections. These curves cannot establish usable power with a hot transformer or a physical speaker.

## Human check

Compare Clean at 11.026 mV peak with the original 198 V record. Inspect all five markers near overload on the voltage graph. Review both windows before accepting a crossing. Preserve a disagreement with the full model.
