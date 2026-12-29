# T05-G inductor matching and idle loss

The return reviewer owns the filter loss model for FB-460.

## Inputs
Read the sealed board, the fitted hot winding, five odd harmonics of each carrier and the earlier heat cases. Check Würth WE-HCI release 26a against the model fields in loss.py.

## Process
Run python3 -B loss.py from this folder. Use --check to compare with the saved results. Hold each load and drive fixed across the three impedance models.

## Outputs
Use [loss.json](evidence/loss.json) for the replacement choke term. See the [decision](../../../circuit-workflow/six-checks.html#filter).

## Human check
Check both legs. Keep capacitor ESR separate. Replace the copper term with the complete impedance term before comparing with the heat allowance.
