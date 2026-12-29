"""Display the dimensional evidence for the Mable study and isolated heater supply."""
from base import *
from catalog import read
from hashlib import sha256

def make():
    data=read('loose_cases')
    for path in [E/'chassis.json',BASE/'drawings/receipts.json',BASE.parents[1]/'mechanical/compact/layout.json']:
        assert sha256(path.read_bytes()).hexdigest()==data['inputs'][path.name]
    tr=data['transformer'];dc=data['converter']
    notes=read('receipts',BASE/'drawings')
    body=read('chassis')['parts']
    assert body['MATR0206']['size']==tr['visual']and body['CONV']['pin_check']==dc['geometric_check']
    rows=[[f"{d['projection_mm']:g}",f"{d['depth_mm']:g}",f"{d['remaining_mm']:+g}"]for d in tr['assumptions']]
    return f'''<section id="casework"><div class="eyebrow">07 &nbsp; / &nbsp; Cabinet allowances</div>
    <h2>Compare the part with the space it needs</h2>
    <div class="split"><div><a class="boardcard" href="view/hardware.html#MATR0206"><img src="evidence/MATR0206-view.webp" alt="Trial model of the Mable effects transformer with five solder tabs"></a>
    <div class="actions"><a href="view/hardware.html#MATR0206" class="dark">Turn the Mable ↗</a><a href="view/hardware.html#FX">Space reservation</a></div>
    <p>Select <b>3 tabs</b> to inspect the opposite side. Select <b>Cabinet space</b> to show the 80 × 63 × 68 mm allowance in orange. Both views refer to one transformer.</p></div>
    <div><h3>Effects transformer</h3>
    <p>The <a href="{tr['source']}">Mable listing</a> specifies vertical mounting. The <a href="packages.html#loose-MATR0206">catalog image</a> shows the AOT-1 EI76×35 mark. The received part has five tabs on one side and three on the other. The model shows those tabs in place of the catalog wires.</p>
    <p>Use the <a href="{notes['fxcore']['url']}#page=1">EI76.2 core family</a> as a comparison. Model a 76.2 × 63.5 mm face with a 35 mm stack. The 25.4 mm center leg and the two 12.7 × 38.1 mm windows follow that reference. Confirm the actual core, stack, bracket and tab dimensions.</p>
    <p>The model measures 76.2 × 62 × 66.6 mm. At the assumed 13.5 mm projection on each side, only <b>1 mm total depth</b> remains. An extra 0.5 mm per side consumes it.</p>
    {math(r'63-(35+2\times13.5)=1~\mathrm{mm}')}
    <p>Keep the feet blank. The separate <a href="https://mableaudio.com/en/productview.asp?sid=10392">horizontal bracket</a> does not establish the vertical mounting pattern.</p></div></div>
    <details class="card"><summary>Check five bracket projections</summary>
    {table(['Projection per side, mm','Across feet, mm','Spare at feet, mm'],rows)}
    <p>The 12 mm case spans 59 mm across the feet. The bobbin flanges span 59.2 mm. The 14 mm case uses all available depth at the feet. The other two directions have 3.8 mm and 1.4 mm of total room at the trial size. Keep all three dimensions open. These comparisons exclude placement error, wire bends, fasteners and extra supports.</p>
    <p>See the <a href="hardware/mable.py">model assumptions</a> and <a href="evidence/loose_cases.json">cabinet comparison</a>. The displayed layers illustrate the stack. They do not set the sheet thickness. The terminal labels identify the two faces for inspection.</p></details>
    <div class="split"><div><h3>Floating heater converter</h3>
    <p>Use the <a href="{esc(notes['THM']['url'])}#page=5">February 7, 2024 Traco drawing</a> for THM 15-2412WI. The trial uses the standard single-output part. Omit the optional remote pin. The five leads project 5.6 mm below the 10.2 mm case.</p>
    {math(r'10.2+5.6=15.8~\mathrm{mm}')}
    <p>Allow 0.5 mm each on the case height and pin length. The upper comparison is 41.1 × 25.9 × 16.8 mm. The 54 × 38 × 25 mm volume has 8.2 mm of height left before supports, wire exits and heat clearance. The diameter is 1.0 ±0.1 mm. The drawing gives ±0.25 mm for pin pitch.</p>
    <p class="warning">Check the actual converter marking. The <a href="{notes['THM']['predecessor']}">four-page sheet</a> gives a different output pin table. Verify the exact option and revision before assigning any pins. This comparison has no electrical connections.</p></div>
    <div><a href="view/hardware.html#CONV" class="boardcard"><img src="evidence/CONV-view.webp" alt="Converter case above five projecting pins"></a><div class="actions"><a href="view/hardware.html#CONV" class="dark">Inspect the converter ↗</a><a href="packages.html#loose-CONV">Drawing</a></div></div></div>
    <p><a href="hardware/converter.py">Pin check</a> · <a href="hardware/reservations.py">Case calculations</a> · <a href="drawings/receipts.json">Source record</a></p></section>'''
