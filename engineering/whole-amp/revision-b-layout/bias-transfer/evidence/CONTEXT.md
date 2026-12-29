# Bias transfer results

Owner: Board reviewer.
Inputs: The four GND pads in the [comparison](../CONTEXT.md).
Process: Validate each board hash and port order in bias_plane.py. Keep solver arrays temporary.
Outputs: One JSON per board and grid. No authorization to operate hardware.
Human check: Compare the two resolutions and check that contact placement has not reversed the probe.

Read transfer.json for the two-grid comparison. Read capacitors.json separately for the wider-feed drawing and the two local capacitor grounds. Compare the AC contribution with different external reference locations.
