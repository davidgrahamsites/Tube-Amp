# Bias resistor screen factory

Input:16 saved bias capacitor decks and the shared ngspice runtime adapter.
Process: `run.py` computes original-case resistor powers and explicit high-source corner decks; zero-voltage initial capacitors use UIC for phase-sensitive turn-on.
Output: sibling `runs/results.json` and `runs/ngspice.log` for the original screen.
Human check: compare original16 maxima against prior dossier and inspect source hashes before relying on extended results.

CB-435. Run check_r40_pulse.py with the project ngspice library, plot_r40_pulse.py on its result, and check_r40_package.py in the KiCad Python interpreter. The package reader opens the native Power and Control board read-only. Compare R40 peak, 100 ms energy and five-cycle mean individually.
