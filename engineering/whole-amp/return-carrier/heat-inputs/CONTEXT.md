# T05-A component heat inputs

**Owner.** This module allocates steady support losses for the native 59 references. It also checks an optional control change in a separate 61-reference model. It never edits the design or estimates installed temperature.

**Inputs.** `basis.py` verifies the native pin map and reads the fitted cases, fixed BD current comparison, support, output capacitor and choke records. `conditions.json` holds source links and explicit trial values. `candidate.py` reads two mainland source records and checks R13, R15 and R16.

**Process.** `support.py` solves the controls and signal filter. Run `python3 -B calculate.py` here with Python 3.10 or newer. Run `python3 -B candidate.py` for the separate control case. Run `python3 -B test_inputs.py` to check the current evidence. Keep the inputs unchanged during each run.

**Outputs.** Read [the allocation notes](index.html). Use [the native JSON model](evidence/inputs.json) for the heat mesh. Substitute [the optional control case](evidence/candidate_controls.json) only with matching parts and nets. The mesh owns dynamic heat and board copper. The 59-reference map remains the baseline. A changed native map requires a fresh review.

**Human check.** Check the two grounded right inputs and the open GAIN upper leg against the carrier. Reconcile one idle case to the single right-off budget. Confirm AVCC coverage before using the reserve. Record any new measurements separately.
