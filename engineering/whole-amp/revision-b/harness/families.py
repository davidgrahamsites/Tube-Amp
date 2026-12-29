"""Candidate interface limits and sources for the wiring register."""

XH='https://www.jst.fr/core/file.get?path=doc%2Fjst%2Ffamily%2Fpdf%2Fexh23.pdf'
PH='https://www.jst-mfg.com/product/pdf/eng/ePH.pdf'
VENDOR='https://www.phoenixcontact.com/en-us/products/'
BUY='../../component-selection/current-build/'
MF='https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/productspecificationpdf/430/43045/PS-43045-001.pdf'
FAMILIES={
# Number of slots, header, wire side, contact, rating scope, wire trial, sources.
 'MF4':(4,'430450402','430250400','430300008','600 V AC RMS or DC agency rating. Check the full application. Do not infer end use from the catalog.',
    '24 AWG UL1330, 7 × 0.20 mm. Verify 1.42–1.85 mm outside diameter.',[MF,'../harness-integration/connector-contract.json','../harness-integration/wire-candidates.json']),
 'ML5':(5,'22232051','22012057','08-50-0032','Header 4 A per circuit, 500 V, 80 °C maximum. Check all five contacts under load.',
    'Verify the exact 4809 crimp, insulation, and 2695-5R housing revision before cutting.',[BUY+'reverb-supply-header-parts.json']),
 'EH2':(2,'B2B-EH-A(LF)(SN)','EHR-2','SEH-001T-P0.6','250 V, 3 A with 22 AWG. Keep below 85 °C including self-heating.',
    'Insulated tails from the white shielded cable. Support the jacket.',[BUY+'spring-tank-header-parts.json','https://www.jst-mfg.com/product/pdf/eng/eEH.pdf']),
 'VH2':(2,'B2P-VH-B(LF)(SN)','VHR-2N','SVH-41T-P1.1','250 V, 105 °C. Standard header rating of 10 A assumes 16 AWG.',
    '20–16 AWG, 1.7–3.0 mm insulation. Measure drop through both leads and both crimps.',[BUY+'aux-bank-connector-parts.json','https://www.jst-mfg.com/product/pdf/eng/eVH.pdf']),
 'C5':(5,'1755765','1757048','Screw','12 A catalog current. Verify surge duty separately.',
    'Use one insulated lead per seat. Verify the maker torque and hot drop. No doubled conductors.',[BUY+'aux-bank-connector-parts.json']),
 'HV2':(2,'1716846 study','1149095 study','Screw','PC 16 advanced. Both list tin contacts, 1,000 V, and 8 kV impulse for III/2. Neither locks. Verify the pair and retention.',
    'For a 0.75 mm² flexible wire check 15–18 mm strip length and 1.2 N·m. Confirm actual transformer lead size. Use separately verified high-voltage insulation and a dead-front enclosure.',
    [VENDOR+'pcb-header-pc-16-hc-2-g-1016-1716846','https://www.phoenixcontact.com/en-de/products/pcb-connector-pc-16-hc-2-st-1016-1149095'])}
for n,h,p in [(2,'1766770','1766990'),(3,'1766783','1767012'),(4,'1766796','1767025'),
              (5,'1766806','1767038'),(6,'1766819','1767041')]:
    FAMILIES['G'+str(n)]=(n,h,p,'Screw',
        'GMSTB, 7.62 mm pitch. Use 630 V III/2 and 12 A as screening limits only. Check the lower rating of each pair.',
        'One conductor per clamp. Review 0.5 mm² for signals and 0.75 mm² for power. For 1766990 verify 7 mm strip length and 0.5–0.6 N·m. Check each size separately.',
        [VENDOR+f'pcb-header-gmstbva-25-{n}-g-762-{h}',VENDOR+f'pcb-plug-gmstb-25-{n}-st-762-{p}'])
for n in (2,3,5):
    FAMILIES['X'+str(n)]=(n,f'B{n}B-XH-A(LF)(SN)',f'XHP-{n}','SXH-001T-P0.6',
        '250 V, 85 °C. The 3 A limit assumes 22 AWG. Verify the actual circuit count.',
        'Use 28–22 AWG and 0.9–1.9 mm insulation. Check 24 AWG switch leads and 22 AWG rails.',[XH,BUY+'pedal-harness-parts.json'])
for n in (2,4):
    FAMILIES['PH'+str(n)]=(n,f'B{n}B-PH-K-S(LF)(SN)',f'PHR-{n}','SPH-002T-P0.5S',
        '100 V, 2 A with 24 AWG. Keep below 105 °C including self-heating.',
        'Check 24 AWG UL3266 in 0.8–1.5 mm insulation. Use a separate insulated tail on the pickup shield.',[PH,BUY+'switch-harness-parts.json'])
