---
id: VAL-087
type: validation
domain: pcb
status: documented
updated: 2026-12-27
---
# U1B board correction and rerun

## Scope
FB-464 follows [the electrical trial](VAL-086-six-design-checks.md). The existing isolated [T05-H project](../../engineering/whole-amp/return-carrier/feedback-layout/board/T05_Return.kicad_pro) already included the correction. Retain H as the routed candidate. Keep G and the original overlay for comparison. No board or package change proved necessary in this replay.

## Evidence
Use the [layout comparison](../../engineering/whole-amp/return-carrier/feedback-verification/index.html), [routed electrical study](../../engineering/whole-amp/return-carrier/feedback-recheck/index.html) and [input hashes](../../engineering/whole-amp/return-carrier/feedback-verification/evidence/checks.json). The native replay checked 30 files and 20 sheets. The three 0603 assignments resolve the footprint warnings. All 799 pins, 608 links and 2,448 shapes matched. No KiCad rule findings or parity differences.

## Decision
Retain 499 Ω from pin 7 to pin 6. Retain the 499 Ω and 2.2 nF series branch from pin 6 to ground. Keep the filter loads at pin 7. Retain R17 at 10 kΩ. U1B cleared the 45° minimum at all tested limits. A 10 mV offset step reached 21.005 mV. Keep recovery on the hardware review list.

## Limits
The [part audit](../../engineering/whole-amp/return-carrier/feedback-verification/evidence/parts.json) leaves C148 paste and joint fit open. Verify pack, payment, CNY price and Shanghai delivery before any order. Keep startup, actual probe loading, full noise, cooling and hardware checks separate. The five other circuit checks use previous B1 or filter inputs. The ground comparison reuses the signed copper solves. Preserve the C26 case limit and restart lockout.
