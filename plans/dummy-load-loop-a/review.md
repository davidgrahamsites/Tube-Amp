# Loop A review history

December 28, 2026. Owner feedback FB-525 through FB-535 and FB-538. Run in the electric Renegade workspace. [Builder review](../../engineering/speaker-load/monitor.html). Four sequential rounds, five plan files per round. Reviews use independent contexts. All fault results here are calculations. No app changes, seller contact, purchases or hardware actions.

| Round | Draft and refinement | Research | Failure review and final findings |
|---|---|---|---|
| [Load](01_load/final.md) | Compare a single resistor, cement parts and shared cooling. Add cable measurement and the unloaded amplifier failure. | Check mounting curves, branch power, fan and adapter candidates. | Include the 4 Ω cable and phase budget, real sine power and the single-open mismatch. Separate prototype approval from qualification. |
| [Monitor](02_monitor/final.md) | Make USB reporting a goal. Separate Mac power from the 12 V adapter. | Check the V2 board rail and the DS18B20 reset reading, range, cable and conversion delay. | Do not rely on a powered buzzer during power loss. Check airflow and a fail-safe source interface. Require a new conversion, three-second timeout and local reset. |
| [Alien Method](03_alternatives/final.md) | Freeze a two-by-two comparison of conventional and combined mechanisms. Use one rule for all four. | Compare nominal heat, open and short faults and control independence. Keep M and N for pricing. | Faults can hide in a passing socket reading. Add a branch check, guard the shared connection and compare complete delivered cost under matched conditions. |
| [Decision](04_decision/final.md) | Review the four-block option in order of dependencies. Include how it replaces the speaker. | Check the manufacturer's tube amp precautions, board power, jack conflict and candidate prices. | Check impedance magnitude and phase at the amplifier end. Include fault timing, protection with the computer absent and a heat stabilization rule. |

Independent reviews for each Plus round used a new critic, a pre-mortem reviewer and a final reviewer. The base final review was repeated with the exact term “magnitude” in place of “amplitude.” No material critique was discarded. The 50-piece option remains a comparison. The design is not released.

## Reproduce the work

Run `python3 -B engineering/speaker-load/individual.py` at the root. The check ends after the four networks at three impedances, 71 individual opens and a symmetry count of 71 short positions. Compare the 8 Ω, 6 by 3 array against a high-tolerance short. Check the price sums and fan heat calculation. Compare [the journal graph](../../docs/design-journal/chapters/scope-link-speaker-load.html#manual-load) with the input values. No code connects to hardware.

The next design work is to obtain the exact resistor curves, check cooling geometry and define a proven shutdown interface. Keep independent proof and the passive speaker path separate from logging.
