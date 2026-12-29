# T05-A allocation evidence

**Owner.** Store only the current calculator output here.

**Inputs.** The [native calculator](../calculate.py) reads the source set in [basis.py](../basis.py). The [control calculator](../candidate.py) reads the resulting map and supplier references.

**Process.** Run the calculator and tests from the parent folder. Replace these files only through their calculators.

**Output.** [inputs.json](inputs.json) provides 59 reference keys per case, independent sensitivity tables and source digests. [candidate_controls.json](candidate_controls.json) replaces a complete heat map for the 61-reference option. Values use SI units unless a key states otherwise.

**Human check.** Compare U1, the two 22 kΩ resistors and the control pull currents against [the notes](../index.html). Confirm the five dynamic references have zero allocated support heat.
