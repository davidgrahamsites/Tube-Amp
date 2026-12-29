# Source observations — 22 November 2026

These are web/catalogue observations, not a checkout, quote, order, received-part inspection or live mainland-RMB stock guarantee. Search-index stock may be stale. Primary manufacturer data controls design; supplier metadata does not release a footprint.

## Molex manufacturer data

- [430450402 header](https://www.molex.com/en-us/products/part-detail/430450402): four circuits, two rows, 3 mm pitch, right-angle, shrouded, PCB location/retention, recommended PCB thickness 1.60 mm. Published mated height 10.29 mm. Gold mating thickness 0.762 µm, tin solder tails. Published 600 V maximum, 8.5 A maximum/contact, −40 to +125 °C, UL94V-0 and 30 mating cycles. These are component limits; no assembly current/voltage/temperature qualification follows from them.
- [Chinese manufacturer page](https://www.molex.com/zh-cn/products/part-detail/430450402) identifies square solder pins and plastic snap-in PCB retention. This must be considered in the hole review.
- [Official header 3D-view PDF](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/3dcadmodelspdf/430/43045/430450402.pdf): part identity and appearance only; no dimensioned pin/drill pattern. Attempt to retrieve the exact sales-drawing PDF did not succeed in this research pass. It is a release hold, not evidence that the drawing does not exist.
- [430250400 housing](https://www.molex.com/en-us/products/part-detail/0430250400): four circuits in two rows, 3 mm pitch; polarized and locking. Published keying field is No. Housing temperature is −40 to +105 °C, lower than the header's published ceiling. Do not transfer the header's +125 °C to the assembled connector.
- [430300008 female contact](https://www.molex.com/en-us/products/part-detail/430300008): phosphor bronze, gold mating 0.381 µm, tin termination, bag packaging, 20/22/24 AWG, maximum wire insulation diameter 1.85 mm, 30 mating cycles, published current maximum 7 A. Complete connector limit cannot be represented as 8.5 A merely because the header says so.
- [43030 series chart](https://www.molex.com/en-us/products/series-chart/43030): `430300007` tin and `430300009` 0.762 µm gold are related bagged 20–24 AWG alternatives; not interchangeable purchase instructions.
- [Common terminal drawing](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/430/43030/430300007_sd.pdf): family drawing lists the plating variants and mating housing series. Download/revision-pin it before releasing crimp tooling and workmanship limits.
- [Tin header 430450400](https://www.molex.com/en-us/products/part-detail/0430450400) and [tin contact 430300007](https://www.molex.com/en-us/products/part-detail/430300007): cost alternative, not mixed-plating substitution. Contact page lists tooling links; verify exact tool applicability and current application specification for the chosen wire before use.

## China supplier evidence

| Candidate | China catalogue | Low-quantity observation | Limit |
|---|---|---|---|
| 430450402, C587568 | [LCSC](https://www.lcsc.com/product-image/C587568.html?whichImg=pcb) | MOQ 1/multiple 1; 1+ USD1.7998; 10+ USD1.5202; indexed stock 1,952 | USD public page; domestic RMB checkout and warehouse dispatch not verified |
| 430250400, C122417 | [SZLCSC](https://item.szlcsc.com/123686.html), [LCSC](https://www.lcsc.com/product-detail/C122417.html) | exact domestic catalogue identity located | quantity price/MOQ not captured reliably; hold |
| 430300008, C587550 | [LCSC](https://www.lcsc.com/product-image/C587550.html) | 5+ USD0.1013; 50+ USD0.081; indexed stock 5,335 | lowest displayed price tier is not independently confirmed checkout MOQ |
| 430450400, C122413 | [SZLCSC](https://item.szlcsc.com/123682.html), [LCSC](https://www.lcsc.com/product-image/C122413.html) | 1+ USD0.4669; 10+ USD0.3749; indexed stock 16,949 | tin alternative; same price/date limitations |
| 430300009, C587551 | [SZLCSC](https://item.szlcsc.com/615321.html) | exact domestic catalogue identity located | optional thicker-gold contact; RMB stock/price unresolved |

Historical quantity correction under FB-089: the previous 20-header/60-contact estimate assumed unwanted pot-side adapters and is superseded. Current PCB-side plan needs 10 headers and 30 signal contacts, plus spares/shield contacts. At the indexed 10+ header tier, ten gold headers total USD15.202; ten tin headers total USD3.749. Do not apply the 50+ contact price to thirty contacts. These are incomplete historical public-USD comparisons, not current RMB quotations. No required adapters or covers belong in the corrected count.

[JLCPCB C587568](https://jlcpcb.com/partdetail/MOLEX-430450402/C587568) was inspected but is not used as a loose-parts purchase source: its page says parts are for PCBA orders and cannot ship separately. It gives a 9.65×12.24×8.77 mm header body envelope and −40 to +105 °C metadata, which differs from the maker's header temperature. Treat body dimensions as planning metadata only until a manufacturer drawing is checked.

## Pot and cable-management evidence

- [Taiwan Alpha manufacturer drawing](https://www.taiwanalpha.com/downloads?id=104&target=products): RV24AF solder-lug style 10 versus separate PCB-pin styles. Existing detailed pot/knob review is `../component-selection/evidence/control-panel-parts-2026-11-21.md`; this task does not re-release its purchase choices.
- [HellermannTyton T18R 111-01950](https://www.hellermanntyton.de/produkte/kabelbinder-innenverzahnt/t18r/111-01950): heat-stabilized PA66 candidate, 100×2.5 mm, −40 to +105 °C, 80 N minimum tensile strength, bundle range 1.5–22 mm. Exact mainland small-pack price/stock not verified. Temperature qualification must use measured chassis location.
- [Delixi maker catalogue hosted by SZLCSC](https://atta.szlcsc.com/upload/public/pdf/source/20180224/C172794_15194367263021363745.pdf): screw saddle `DHASTM1`, 15×10×7 mm, 5 mm strap opening and 4 mm mounting hole, PA66. Catalogue pack 1,000 is poor for one amp; smaller domestic quantity and temperature data unresolved. Not approved for mounting.
- [Alpha Wire 1173C manufacturer page](https://www.alphawire.com/products/cable/alpha-essentials/communication-and-control-cable/1173c): investigated and rejected as the shielded-cable pick. It is three 22 AWG conductors without a shield in its construction table. Manufacturer distinguishes 150 Vrms UL AWM Style2576 qualification from a 300 Vrms engineering property; these must not be conflated. Its −20 to +80 °C limit and 10×diameter bend radius also need location/fit review. No cable selection is claimed.
