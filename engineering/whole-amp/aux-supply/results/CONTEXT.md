# Auxiliary supply evidence
Owner: Renegade integration. Inputs: native CLI exports and guarded correction receipts.
Process: retain one baseline and one final export for this engineering checkpoint; no release CAD copies.
Outputs: checks, XML, ERC and changed-sheet PDF; source artifacts remain in their owning modules.
Human check: compare electrical correction and unchanged topology separately from schematic readability and full supply qualification.

The envelope subfolder owns the current raw-supply matrix and conditional thermal/preload results. It is separate from the historical C212 native exports; neither evidence set certifies the full supply.

CB-169. u4-foldback.json records the forced-enabled U4 output-short tests and slow-fuse input floors. Check the simulated startup load law before using a recovery result.

CB-171. u4-board-load-cutoff.json holds the 24 startup runs, 12 paired isolated faults, six repeated pulse trains and Claude sensor-failure results. Compare runs at the same source voltage and load law.

CB-178. u4-pulse-memory.json contains sixteen shared-timer and twenty separately timed LTspice cases. Compare the same observation window at both raw voltages. Inspect latch state, regulator enable, bus voltage and terminal energy together.

CB-179. u4-independent-shutdown.json records fault response for each shutdown wire, both wires, storage capacitor faults and downstream startup controls.

CB-179 restart follow-up. u4-restart.json covers eight programmed raw-rail dips. Use the pre-fault and post-trip readings to distinguish a successful restart from a circuit that never ran.
