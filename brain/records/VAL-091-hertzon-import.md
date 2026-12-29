---
id: VAL-091
type: validation
domain: pcb
status: documented
updated: 2026-12-27
---
# Hertzon import of the B1 boards and T05-K

## Claim and revision
FB-478. Integration checked whether the released KiCad importer could build a model of each board. Scope was one local software check per board. Keep all native designs and the existing release holds unchanged.

## Method
Use [Hertzon v0.4.28](https://github.com/c8501024/Hertzon/tree/v0.4.28) on Apple silicon. The project used KiCad 10 files. The temporary environment used Python 3.13.18, NumPy 2.5.5, Shapely 2.2.0 and KiCad Prism Geometry 0.1.0. The wheel matched the release lock file. The default Intel Python could not load the Apple silicon package. Native Python worked.

Run [board.load, board.plan and board.build](https://github.com/c8501024/Hertzon/blob/v0.4.28/hertzon/pcbimport/board.py) with true arcs, the complete board and a new in-memory project for each file. Compare copper layer counts, named nets and drill totals with the native files. Count each via and each drilled pad once. Check warnings and verify the source file hashes after import.

## Actual result

| Board | Copper layers | Named nets | Holes and slots | Source SHA-256 prefix |
|---|---:|---:|---:|---|
| [B1 Main](../../engineering/whole-amp/revision-b-layout/mated-review/main/Main_B.kicad_pcb) | 6 | 105 | 341 | `0dcc29f95f7cad88` |
| [B1 Power and Control](../../engineering/whole-amp/revision-b-layout/mated-review/power/PowerControl_B.kicad_pcb) | 8 | 141 | 478 | `4bf7a5ee38d10ccb` |
| [B1 Reverb](../../engineering/whole-amp/revision-b-layout/mated-review/reverb/Reverb_B.kicad_pcb) | 4 | 65 | 191 | `59be53dcddeb3062` |
| [T05-K effects return](../../engineering/whole-amp/return-carrier/revision-k/board/T05_Return.kicad_pcb) | 8 | 191 | 545 | `b943a5289e8286b1` |

All four models built. All named nets appeared in the import. Reverb also had an unnamed copper group. The one warning matched the [NT630 return junction](../../engineering/whole-amp/revision-b-layout/build-review/evidence/inspection.csv#L397). Its footprint joins DRIVE_REF, GND and PICKUP_REF on pads 1, 2 and 3.

## Evidence and limits
The [importer](https://github.com/c8501024/Hertzon/blob/v0.4.28/docs/PCB_IMPORT.md#kicad-boards) omitted both solder masks. It modeled plated holes as filled conductors. It repaired touching copper boundaries on Power and Control layers In1, In3, In4 and In6 and T05-K layers In3 and In4. It kept straight segments on two Power shapes and one T05-K shape. Check these regions against KiCad before using a field result. Count agreement alone cannot establish copper fidelity.

## Scope and follow-up
For a first comparison, use the separate [T05-K board](../../engineering/whole-amp/return-carrier/revision-k/index.html). All four requested 50 Ω ports reached GND on In1.Cu. U2 pins 23 and 21 are OUTPL and OUTNL. Pins 10 and 11 are LINP and LINN. Compare high-frequency coupling into the input pair from the switching traces before L1 and L2. Include the return planes. Use the actual drive and load impedances to interpret the result. The port reference alone gives no operating voltage.

No solid geometry check, mesh, field solution or measurement ran. No interference was established. Keep the [switching models](../../engineering/whole-amp/return-carrier/playing-level/recovery/index.html) and bench checks for circuit behavior. No build task closed.

## FB-480 follow-up
The later [boundary checks and field study](VAL-092-hertzon-coupling.md) cover the six repairs and U2 on T05-K. The original import results above describe FB-478 only.
