# Retain independent shutdown results

The T06 supply reviewer owns this numerical evidence.

## Inputs

Read [the replay instructions](../CONTEXT.md) and the [design comparison](../index.html).

## Process

Bind each result to the generated circuit and settings. Keep original charged controls, new voltage-only cases and new current-trip cases separate. A retained replay with a different time step is another run, not another physical configuration.

## Outputs

- [Summary](summary.json) records the inputs, output identities, coverage and charge budget.
- [Even cases](runs-0.json) and [odd cases](runs-1.json) hold 58 base checks. [More](more.json) holds 18 additional challenges. The short-gap record includes the intended 3 µs interruption.
- [Return choices](return.json) holds 28 receiver comparisons.
- [Even interlock cases](witness-0.json) and [odd interlock cases](witness-1.json) hold 32 checks including the two failed common-path cases. [Timing](timing.json) includes three phase, release and delay checks.
- [Ports](ports.json) holds nine matched current replays and a low-bias check. [Full start](full.json) holds the single 14 s coupled startup.

## Human check

Check the measured current terms in rows 9, 13 and 17 of the port record against the matching voltage cases. Compare row 29 of the interlock record with the refined phase check. The two absolute delay origins and the 297.4 V design boundary have different meanings.
