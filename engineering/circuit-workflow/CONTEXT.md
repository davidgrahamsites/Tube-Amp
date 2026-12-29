# Circuit review workflow
Owner: root integration agent. One job: retain a reproducible installed circuit-design skill.
Inputs: ../../plans/circuit-skill-readable-schematics/final.md and pinned research evidence. Process: skill/ owns stable instructions and bundled helpers; evidence/ owns original backup, install hashes and validation. Circuit and board products remain in ../whole-amp/. Outputs: installed and reproducible skill package. Human check: follow skill/SKILL.md cold to the humanizer and inspect the circuit review gates.

Tube simulation guidance lives in [tube-amp-design-skill](tube-amp-design-skill/SKILL.md). The project-specific comparison and design consequences live in the [solver review](../whole-amp/simulation/solver-sources.html).

The [course application review](fundamentals-build-review.html) owns the build-specific reading of the Vacuum Tube Fundamentals recordings. Source audio identities and speech transcripts are in the [lesson index](../../sources/tube-fundamentals/index.html).

The [radiation review](radiation-review.html) applies the [Scher lesson](../../sources/scher-radiation/CONTEXT.md) to the charging leads, K3 release network and spring pickup. Verify the selected coil circuit against the board before routing.

FB-344. [Six follow-up lessons](six-lessons.html) apply the [source set](../../sources/scher-six/CONTEXT.md) to the PCB restart and the [signal checks](../whole-amp/simulation/signal-checks/index.html). Verify R31 against T2 before accepting a change of tap.

FB-364 and FB-365. Use the [four video checks](mselectronic.html) to separate the instrument path from amplifier behavior. Keep the [worked examples](tools/CONTEXT.md) separate from circuit simulations.

## Measurement review

Read the [four MS Electronic reviews](mselectronic.html). Apply the [measurement checks](tube-amp-design-skill/references/measurement-checks.md) to the active circuit. Verify both copies against the [skill manifest](evidence/tube-amp-skill.json). Recheck the proposed probe, return path, relay current and sample timing at the actual terminals.

Use the measurement reference for winding identification, fixed trim, repeated overloads and passive discharge. See [the three matched windings](../whole-amp/revision-b/winding-gain.html), [the two overloads](../whole-amp/revision-b/surge.html#resolution) and [the stored energy review](../whole-amp/revision-b/storage.html). Keep the design values in the project.

FB-455 through FB-459. Read the [20 video comparisons](rosenberg.html) against the [channel and course records](../../sources/rosenberg/CONTEXT.md). The two [calculation tools](tools/CONTEXT.md) read frozen inputs. Check the assumed extra series loss before applying an effects-return conclusion.

FB-460. Follow the [six circuit checks](six-checks.html). Keep current sources in their own modules. Read the B1 supply, ground and signal checks separately from the T05-G change.

FB-505 and FB-506. Read [two checks worth keeping](buildwithtrace.html) for J1105 and the two filter capacitors. See the [three Shorts](../../sources/buildwithtrace/CONTEXT.md) for source limits.
