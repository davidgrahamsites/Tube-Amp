# China wiring evidence — 22 November 2026

Owner: panel-harness sourcing. Status: candidates and exclusions; no purchase or manufacturing release. Manufacturer limits control compatibility. Catalogue listings and indexed prices do not prove current domestic warehouse stock, checkout quantity or RMB delivered price.

## Connector and wire pairing

Preferred candidate PCB interface: Molex 430450402 gold header, 430250400 housing, 430300008 gold female contact. Ten headers, ten housings and thirty signal contacts, plus spares and any separately qualified shield contacts. The lower-cost alternative is 430450400 tin header with 430300007 tin contacts. Pot-side adapters are not required by FB-089.

[Molex 430300008](https://www.molex.com/en-us/products/part-detail/430300008) accepts 20/22/24 AWG and at most 1.85 mm insulation diameter. Thus the conductor gauge alone cannot select the wire. Header, housing, contact and wire limits must all be met. The assembled connector's thermal limit is not the wire's thermal limit.

| Candidate / exclusion | Primary evidence and China route | Decision / hold |
|---|---|---|
| Molex gold header 430450402 / C587568 | [LCSC listing](https://www.lcsc.com/product-image/C587568.html?whichImg=pcb), indexed MOQ 1 | Preferred candidate only. Exact drilling drawing, footprint and domestic RMB dispatch remain unresolved. |
| Housing 430250400 / C122417 | [SZLCSC](https://item.szlcsc.com/123686.html) | Exact catalogue identity; current price and stock not reliably available. |
| Gold contact 430300008 / C587550 | [LCSC listing](https://www.lcsc.com/product-image/C587550.html), indexed 5+ price tier | Price tier is not confirmed MOQ. Crimp tool/application specification still required. |
| Tin header 430450400 / C122413 | [SZLCSC](https://item.szlcsc.com/123682.html) | Domestic catalogue identity; pair with tin contacts. No current RMB stock claim. |
| UL1015 22 AWG PVC wire, example OD 2.40 mm | [Chinese manufacturer construction table](https://www.zjjhcable.com/product/ul-cable/ul-electronic-wire/ul1015-ul-electronic-wire.html) | Reject this construction for the 1.85 mm contact insulation limit. Do not shave insulation to make it fit. UL style is not one exact construction. |
| SORM UL1330 24 AWG, 19/0.12, nominal OD 1.60 mm | [Dongguan manufacturer](https://www.sorm.com.cn/en/pd.jsp?id=18): FEP, 600 V, 200 C | Candidate insulated signal wire. Need maximum OD tolerance, conductor finish, approved crimp and small-order quantity/price. No shield. |
| MISUMI MAST-UL1330HB-0.2-BK-10 | [China catalogue](https://www.misumi.com.cn/pdf/el/2014/cn4233.pdf), 24 AWG FEP, nominal OD 1.74 mm, 600 V, 200 C, historical 10 m order units | Current [China family guide](https://www.misumi.com.cn/pr/vona/el_201811/) still lists family. Historical catalogue is not current stock. Confirm maximum OD, finish/crimp compatibility and RMB quote. No shield. |
| MISUMI HSHTD-3.2-5P heat-shrink | [China catalogue search evidence](https://www.misumi.com.cn/pdf/el/2018/cn1418.pdf): 1 m x5, 3.2 mm before shrink / 1.06 mm recovered, 125 C, 600 V | Research lead only; PDF fetch failed this pass. Size must fit actual soldered lug and wire, and local heating must not damage pot. Current sale/stock and exact specifications need confirmation. |

No 24 AWG wire in this table is approved as heater, transformer, mains or protective-earth wiring. Those circuits need their own current, fault, insulation, temperature and terminal review. No shielded cable is selected yet; low-level high-impedance runs also need capacitance-per-metre and final length verification.

## Retention and joint insulation

Use insulated stranded conductors, individually sleeved pot solder joints and chassis-fixed strain relief. Screw-mounted clamps carry harness loads; connector contacts and solder lugs do not. Use controlled service loops with no cable across a drill-access corridor. The removable wooden back carries no electrical harness.

The existing HellermannTyton 111-01950 tie and Delixi DHASTM1 saddle are still candidates/unselected respectively; see `evidence.md`. A 1000-piece pack is poor for one amp and no smaller confirmed purchase has been found. Do not substitute an undocumented generic tie, adhesive pad or sleeve as released material. Temperature rating must cover the actual location with margin.

## Purchase and integration holds

Obtain complete exact-part pricing for one build, including housings, contacts, compatible wire, sleeves, labels and screw clamps. Confirm domestic dispatch and small quantities. Check connector drawing including non-round pins and retention holes. Qualify crimp tooling and wire pair; do not solder a crimp as a workaround. Confirm physical cavity numbering, wrong-plug protection, insulation, cable capacitance, harness lengths, populated fit and service access before fabrication.

Human check: compare the actual wire spool marking and measured insulation diameter against the contact application specification; inspect a sample crimp and perform the specified pull test before building ten harnesses. Procurement and physical checks remain open.
