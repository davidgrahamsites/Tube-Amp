# Matched comparison for the passive load

Reject a total open on one failed element. Rank by worst open mismatch, heat burden as a share of rating, then labor and delivered cost. No operation on any fault. Turn off the amp. Disconnect its speaker cable before changing sockets. Check the resistance at the free amplifier-end plug. Match the tap before reconnecting. Keep the 12 V cooling and the USB-powered logger fixed. Assess topology at nominal R. Require measurements before rating either design. Use identical deskside checks and time per card.

## Mechanisms and limits

- A. [RX24 metal case](https://www.qingdadianzi.com/en/h-nd-119.html) spreads heat into a mounting plate. Assume correct interface and torque. No specific heat sink has been proven.
- B. [Parallel current sharing](../../../engineering/speaker-load/individual.py) leaves a path if one branch fails. A common terminal can still open. Nominal arithmetic only.
- C. [RX27 cement](https://www.qingdadianzi.com/en/h-nd-74.html) can distribute heat through separate bodies. Check the exact noninductive winding, temperature rise and spacing. No rating transfer.
- D. [NSZ20A](https://yageogroup.com/content/datasheet/asset/file/YAGEO-SQZ_NSZ_DATASHEET) allows a single stocked value to be arranged in different series strings. Confirm 16 Ω, tolerance and local pricing. No assembled test.
- E. [Temperature reporting](https://www.analog.com/en/products/ds18b20.html) and independent [airflow proof](https://www.orientalmotor.com/cooling-fans/technology/cooling-fan-structure-overview.html) belong to every option. Probe range and thermal lag remain open.

## Frozen cards

| Card | Mechanism and benefit | Prerequisite, failure, effort and decision check |
|---|---|---|
| K | A. One metal part per socket minimizes wiring. | Verify a 200 W mount. One open removes the load. Low wiring effort. Reject on a single loss of path. |
| L | A+B. Two metal parts of twice the wanted resistance halve normal heat per part. | Need a shared sink. An open doubles resistance. Moderate work. Compare hottest case and mismatch. |
| M | B+C. Four separate 100 W blocks of four times the target resistance spread heat without a common metal sink. | Require fan ducts and four each of 16 Ω, 32 Ω and 64 Ω at 100 W each. One open raises R by a third. Moderate work. Check hottest block. |
| N | B+D. Use 16 Ω throughout in 8 parallel strings of 2 series parts for 4 Ω, 6 of 3 for 8 Ω and 4 of 4 for 16 Ω. One stock value reduces spares. | Need 50 parts and guarded supports. One open removes a string. High wiring effort. Check current sharing and temperature. |

K and L are conventional. M and N are combinations of ordinary mechanisms. No novelty claim. Keep the required 200 W target, 20 Hz to 20 kHz, ±5% cold and hot resistance and magnitude and ±5° phase. Match 40 °C inlet stress and compare measured flow through each assembly. 

## Review

[Desk model](../../../engineering/speaker-load/individual.py). K loses its path. L doubles resistance. M and N tie on worst open at +33.3%. M has a 50% nameplate burden and N reaches 62.5%. Holding total power fixed after one open pushes the hottest remaining part to 66.7% and 83.3% respectively. At nominal fixed voltage, surviving intact strings keep their original power. A short in M shorts the input. At a fixed 28.28 V RMS, shorting one 16 Ω part in an N string on the 4 Ω setting puts 50 W on its partner. This is 250% of its nominal rating. With all remaining parts at +5%, a short in the 6×3 or 4×4 array reads 96.92% of nominal resistance and could escape a ±5% check. Neither fault is acceptable. No claim about the actual amplifier transient.

Price M first for fewer joints. Keep N for an alternate thermal and sourcing comparison. Require independent open and short protection, qualified cooling, real quotes and source shutdown. Do not use a temperature monitor for fast electrical faults. Check the exact 100 W and 20 W values before adoption. A heat sink or additional probe cost could reverse the choice.

## Matched checks and stop rules

1. Check exact CNY terms, tolerances and derating for both lists in parallel (1 h plus replies). Stop if the maker cannot attest to the winding and installed power. Compare delivered CNY totals to Songjiang including mounting, cooling, probes, protection and shipping. Separate labor and estimates. Keep M and N on hold until proven. Reject a DC current sink, phone-controlled selection or software-only trip. No USB power for cooling.
2. Check every branch and the shared plug, cover and common conductor (1 h). Include individual short circuits, broken common wire, fan, adapter, blocked air, detached probes and hot restart. Verify detection and safe source stop timing with a separate simulator before considering an amplifier test. Stop if a fault escapes or timing is unknown.
3. Compare M against N behind the same sockets at identical inlet temperature, mounted air delivery, cable, meter and sine power. Change the network and necessary support only. Use a qualified limited source, never the tube amp for a fault. Verify 20 Hz to 20 kHz at cold and hot conditions. Start low. Do not escalate after an out-of-limit result. Require impedance and thermal limits including uncertainty. Allow one test day per design after separate authorization.
4. Locate every body hot spot at 200 W with a calibrated reference and compare readings to each reporting and trip sensor. Use at least 1 h per setting, through stabilization and cooldown. Stop before a limit less error and remaining heat rise. Reject missed hot spots, hot restarts, an unsensed common fault or excess phase. No present powered work or purchase.
