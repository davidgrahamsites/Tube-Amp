# Electric Guitar Amp

Active branch: `electric-guitar-amp`.

One electric Renegade has two manual mains settings, **120 V at 60 Hz and 220 V at 50 Hz**. Set the voltage with the cord unplugged. The proposed selector switches the floor-mounted Hammond main transformer, the Triad auxiliary transformer and the matching inlet fuse together. CB-325 checked both winding and fuse connections against the selector’s numbered contacts. Final fuses, selector fit and operation on both supplies need prototype verification. The existing 220 V CAD filenames identify the original drawing set. [Mains scope decision](brain/records/DEC-015-switchable-mains.md) · [Selector wiring and checks](engineering/whole-amp/simulation/main-supply-review.html#cb325)

This build preserves the original six-tube Renegade amplifier with solid-state-driven spring reverb, constant dry signal and the existing yellow-tweed cabinet requirements. Current schematic, board drafts, selected BOM, simulation evidence, received-hardware photographs, source documents and ICM history are included.

This is an engineering checkpoint, not a fabrication release. Start with [PROJECT_STATUS.md](PROJECT_STATUS.md) and [CONTEXT.md](CONTEXT.md). In particular, three boards still need routing, exact component selection is incomplete, expression control remains pending and assembled fit has not been verified.

The user authorized a separate `acoustic-guitar-amp` build on 20 November 2026. Create it from the verified electric checkpoint after the current project is committed and pushed. Acoustic-specific input buffering and speaker/crossover work belongs on that branch. Acoustic-use research in this checkpoint is retained conversation/evidence; it has not changed the electric circuit.

Both builds require proper replaceable tube sockets, with socket/retainer and tube-removal clearances included in the mechanical design. See the canonical requirements in the handoff.
