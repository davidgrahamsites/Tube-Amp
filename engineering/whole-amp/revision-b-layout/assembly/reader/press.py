"""Read the production receipts. Keep four proposed boards separate from three other files."""
from base import *
from catalog import read
from hashlib import sha256
JLC='https://jlcpcb.com/capabilities/Capabilities?type=1'
TI='https://www.ti.com/lit/ds/symlink/'
JST='https://atta.szlcsc.com/upload/public/pdf/source/20171026/C131342_15089839687311058815.pdf#page=1'
SOURCE='../../../../sources/gerberfiles/index.html'
NAMES={'Main_P1':'Main P1','Panel_P1':'Panel P1','PowerControl_P1':'Power and Control P1','Reverb_B':'Reverb B','T05_Return':'T05 test board','Main_B':'Earlier Main','PowerControl_B':'Earlier Power'}
def gap(sides):
    return min(a['minimum_within_08'][0]for a in sides if a['minimum_within_08'])
def drill(v,k):return v['holes']['drills'][k]['total']

def inventory(data,keys):
    rows=[]
    for name in keys:
        q=data[name]
        f=q['files']
        p=q['placement']['by_type']
        a=q['lands']
        ring=a['minimum_ring'][0]
        rows.append([NAMES[name],f['copper'],f['gerbers'],drill(q,'PTH'),drill(q,'NPTH'),p['pin'],p.get('surface',0),q['placement']['records'],f'{ring:.4f}'.rstrip('0')])
    return table(['Board','Copper layers','Gerbers','Plated','Unplated','Through-hole parts','Surface parts','Positions','Min. ring, mm'],rows)

def silk(data,keys):
    rows=[]
    for name in keys:
        q=data[name]
        before=[a['print']for a in q['sides'].values()]
        after=list(q['proof']['pages'].values())
        rows.append([NAMES[name],f'{gap(before):.3f}',sum(len(a['under_015'])for a in before),sum(a['thin']for a in before),f'{gap(after):.3f}',sum(a['thin']for a in after)])
    return table(['Board','Native gap, mm','Strokes too close','Thin strokes','Proof gap, mm','Thin in proof'],rows)

def paste(data,keys):
    rows=[]
    for name in keys:
        q=data[name]
        sides=list(q['sides'].values())
        areas=[r['min_area_perimeter'][0]for r in sides if r['min_area_perimeter']]
        brief=f'{min(areas)/.125:.3f}'if areas else '—'
        fail=[sum(r['stencil'][i]['below_066']for r in sides)for i in range(4)]
        rows.append([NAMES[name],sum(r['paste_count'] for r in sides),brief,*fail])
    return table(['Board','Openings','Min. ratio at 0.125 mm','Low at 0.10','Low at 0.12','Low at 0.125','Low at 0.15'],rows)

def chips(data):
    rows=[]
    for name in ['Main_P1','PowerControl_P1','Reverb_B','T05_Return']:
        q=data[name]['caps']
        def nearest(key):
            (d,r),v=min((t[key],t['ref'])for t in q)
            return f'{v} to {r} · {d:g} mm'
        d,ref=min((t['edge'],t['ref'])for t in q)
        rows.append([NAMES[name],len(q),nearest('connector'),nearest('mount'),f'{ref} · {d:g} mm'])
    return table(['Board','Capacitors','Nearest connector land','Nearest mounting feature','Nearest edge'],rows)

def ring(q):
    # Draw J902 pin 2 in its local footprint coordinates at 72 pixels per millimeter.
    old,new=q['before'],q['after']
    def pin(t,x,title):
        w,h=t['dim']
        radius=36*w
        return f'''<g transform="translate({x},104)">
        <text y="-82" fill="#fcfdff" font-weight="700">{title}</text>
        <rect x="{-radius}" y="{-36*h}" width="{2*radius}" height="{72*h}" rx="{radius}" fill="#efb965"/>
        <circle r="27" fill="#0d2132" stroke="#fbefd4" stroke-width="1"/>
        <path stroke="#922f12" stroke-width="4" d="M 27 0 H {radius}"/>
        <text y="92" fill="#f5fafb">{t['ring']:.3f} mm ring</text>
        </g>'''
    return f'''<svg style="width:100%;max-width:535px;display:block;border-radius:12px" viewBox="0 0 490 218" role="img" aria-label="The narrow copper ring at pin 2 increases from 0.225 to 0.320 millimeters. The hole stays the same."><rect width="490" height="218" fill="#15344d"/><g font-family="Arial,sans-serif" font-size="16" text-anchor="middle">{pin(old,123,'Before')}{pin(new,367,'Panel P1')}</g></svg>'''

def make():
    record=read('production');data=record['files'];active=record['p1'];drc=read('drc')['boards']
    extra=['Main_B','PowerControl_B','T05_Return']
    u=read('u210_trial')
    assert set(active+extra)==set(data)==set(drc)
    for name,q in data.items():
        assert q['board']==drc[name]['board']==sha256((BASE/'review'/(name+'.kicad_pcb')).read_bytes()).hexdigest()
    assert u['source']==data['PowerControl_P1']['board'] and not u['drc']and not u['adopted'] and not u['opens']
    assert dict(u['placement'],sha256=u['placement_with_original_name'])==data['PowerControl_P1']['placement']and u['holes']==data['PowerControl_P1']['holes']
    panel=data['Panel_P1']['J902'];r=data['Reverb_B']['R605']
    assert len(r['prior_equal'])==14 and r['corrected']==88 and r['removed']['Ref']=='R605'
    assert panel['after']['ring']==.32 and data['T05_Return']['shapes']['U5']['closest_openings']==.12
    assert data['PowerControl_P1']['shapes']['U210']['pad25']['fill']==.7548
    assert sum(data[k]['files']['gerbers']for k in active)==54
    assert sum(drill(data[k],z)for k in active for z in ('PTH','NPTH'))==1028
    assert sum(q['paste_count'] for k in active for q in data[k]['sides'].values())==328
    body=heading('P1 assembly  /  Output inspection','What the board files will tell the shop','Four boards carry 436 placement records. The panel has wider connector pads. The reverb list now leaves one external resistor off the board. Keep fabrication on hold.')
    body+=f'''<div class="actions">{link('#r605','R605')}{link('#j902','J902')}{link('#print','White print')}{link('#stencil','Stencil')}{link('#u210','U210')}{link('#caps','Capacitors')}{link('#other','Other files')}{link(SOURCE,'39 channel entries ↗')}</div>
    <section><h2>Four proposed boards</h2>{inventory(data,active)}
    <p>Check all 54 layer files against the job list. The 975 plated and 53 unplated drill records match the native holes and slots. Position, cutter diameter and slot travel agree within 0.0005 mm at the exported precision. These numbers describe the files. They do not measure the finished holes.</p>
    <p>All 317 through-hole and 119 surface positions match the intended part IDs, coordinates, side and rotation. Keep manual work separate from machine placement. Confirm the actual machine origins, pickup points, tape orientation and zero angles before programming the line.</p></section>
    <section id="r605"><div class="eyebrow">01 &nbsp; / &nbsp; Reverb B</div><h2>Leave the R605 position empty</h2>
    <p>Use one external 220 Ω resistor. Keep the board connections to <b>DRIVER</b> and <b>DRIVE_CAP</b>. The previous export put R605 on the placement list as well. The review copy now omits it. Keep the external part in the amplifier parts list. Apply this instruction separately to any assembly bill of materials.</p>
    <p>Recreating the original flag gave 89 positions. The new list retains the other 88 without a change. Eleven Gerbers, both drills and the IPC-D-356 netlist match after removing export times. {link('view/index.html#reverb/R605','Inspect the landing pads')} · {link(SOURCE+'#item-5','Watch the placement check')}</p></section>
    <section id="j902"><div class="eyebrow">02 &nbsp; / &nbsp; Panel P1</div><h2>Check J902 at the panel edge</h2>
    <div class="split"><div class="card">{ring(panel)}<p>Pin 2 shown in local coordinates. Red marks the narrow copper ring. All three pads now measure 1.39 × 1.75 mm. The footprint stays on the back.</p></div>
    <div><p>Keep the 2.00 mm pitch and 0.75 mm nominal holes. The trial also moves the white print clear. The new minimum print gap on the back is 0.210 mm. All 46 terminal assignments remain the same.</p>
    {math(r'r=(w-d)/2=(1.39-0.75)/2=0.320\,\mathrm{mm}')}
    <p>Here, <i>w</i> is the narrow pad width and <i>d</i> is the centered hole diameter. The previous ring measured 0.225 mm. Compare with {link(JLC,'the 0.254 mm reference for 2 oz copper')}.</p>
    <p>{link('view/index.html#panel/J902','Open J902 in 3D')} · {link('fit.html#seating','Check the mating stops')}</p></div></div>
    <p>The {link(JST,'JST side-entry drawing')} gives 0.70 to 0.80 mm as the hole guide. Applying the shop’s ordinary through-hole tolerance of −0.08 to +0.13 mm to 0.75 mm gives 0.67 to 0.88 mm. At 0.88 mm the centered ring is 0.255 mm. Require a specific finished-hole and registration agreement. Check the actual header. Pins 1 and 3 still fail the model fit screen. Widening copper cannot correct the housing or lead geometry.</p></section>'''
    return system('print','Board output checks',body+details(data,active,extra),TERMS)

def details(data,active,extra):
    capacitor='https://pim.murata.com/asset/pim4/ceramicCapacitorSMD/KC355_V01_E-EN_PDF_CERAMICCAPACITORSMD?lastModifiedDatetime=20250821135055#page=17'
    formula=math(r'R=\frac{A}{P t}=\frac{0.142022}{1.5975904\times0.125}=0.711')
    web=math(r'0.200-2(0.040)=0.120\,\mathrm{mm}')
    coverage=math(r'\frac{6(1.04)(1.17)}{(2.65)(3.65)}\times100=75.48\%')
    return f'''<section id="print"><div class="eyebrow">03 &nbsp; / &nbsp; Blue mask and white lettering</div>
    <h2>Check the ink before printing</h2>
    <p>Compare the finished strokes on both sides with the nearest mask opening. Use 0.15 mm for the gap and stroke width. Use 1.0 mm for text height. These are trial comparison values from {link(JLC,'the process table')}. The white part IDs and the other marks have separate checks.</p>
    {silk(data,active)}
    <p>Main C7 had a 0.090 mm gap. Reverb C607 had 0.110 mm. Temporary prints widen both outlines, adjust JR2, shift the Q1 and U3 dots and increase thin strokes. The proof clears the opening and stroke checks on all four boards. Only Panel P1 has those results in the native file. The other proofs need a library update and a check of label legibility with the parts installed.</p>
    <p>The screen uses actual plotted line segments. One letter can have several strokes. The checks do not certify the color, text spacing, solderability or registration of a finished board.</p></section>
    <section id="stencil"><div class="eyebrow">04 &nbsp; / &nbsp; Solder paste</div><h2>Discuss stencil thickness with the assembler</h2>
    <p>Use the {link(SOURCE+'#item-2','area ratio of 0.66')} as a screening value. Each “Low” column counts openings below that value at the stated thickness in mm. Panel P1 has through-hole parts only.</p>
    {paste(data,active)}
    <p>For each connected opening, divide its area <i>A</i> in mm² by the wall area. Wall area equals the opening perimeter <i>P</i> in mm times stencil thickness <i>t</i> in mm. The tightest P1 opening is on U210. The rounded shape comes from the paste plot.</p>{formula}
    <p>At 0.15 mm the same ratio falls to 0.593. At 0.125 mm all 328 openings clear the screen. Confirm the profile, paste, tolerance and release with the actual assembler. No paste or mask opening on these plots overlaps a drilled via hole.</p></section>
    <section id="u210"><div class="eyebrow">05 &nbsp; / &nbsp; Power and Control P1</div><h2>Keep U210 on the process review list</h2>
    <div class="split"><div class="card"><h3>Current TI pattern</h3><p>All 24 lead pads measure 0.24 × 0.60 mm. The gap is 0.26 mm. {link(TI+'tps2660.pdf#page=49','TI shows this pattern')}. The narrow side is 0.01 mm under the {link(JLC,'comparison shop’s listed minimum')}. Ask the fabricator to confirm the process before selecting this option.</p>
    <p>{link('view/index.html#power/U210','Inspect U210')} · {link(TI+'tps2660.pdf#page=50','TI stencil example')}</p></div>
    <div class="card"><h3>Temporary 0.25 mm option</h3><p>Increase the pad and mask width to 0.25 mm. Keep paste at 0.24 mm. The nominal gap becomes 0.25 mm. Only the U210 footprint name changes in the 209-row placement file. The drill results match. KiCad found no violations or open connections in the separate trial.</p><p>Both width and gap sit at the respective limits. Confirm registration and solder joints on the first article. Keep the TI pattern until the shop answers. {link('evidence/u210_trial.json','Trial results')}</p></div></div>
    <p>Use the six original stencil windows for pad 25. The copper connects to <b>BRK_RTN</b>. Retain the separate brake return. The nominal printed area as a percentage of the exposed area is</p>{coverage}
    <p>The seven narrow extensions hidden by mask on U210 and U3 are copper connections. They do not create seven extra stencil openings. Review those connections as tracks.</p></section>
    <section id="caps"><div class="eyebrow">06 &nbsp; / &nbsp; Mechanical load</div><h2>Support the board beside the plug</h2>
    <p>Check {link('view/index.html#power/C355','C355')} near {link('view/index.html#power/JC031','JC031')} first on P1. Inspect C638 near H2 on Reverb. Follow the {link(capacitor,'general ceramic capacitor handling guidance')}. Check bending when plugging in, tightening hardware or separating boards.</p>
    {chips(data)}
    <p>Each distance is the shortest plan distance from a capacitor solder land to the named feature, on either side. The first three rows cover 26 chip capacitors in the P1 drawing register. The panel has none. T05 is separate. These distances rank inspection points. They do not predict stress or cracks.</p></section>
    <section id="other"><div class="eyebrow">07 &nbsp; / &nbsp; Reference and test files</div><h2>Keep these three files out of the P1 order count</h2>
    {inventory(data,extra)}
    <p>Earlier Main has 32 plated pads below the 0.254 mm ring comparison. Its old control headers are absent from Main P1. Earlier Power retains its original holes. The separate T05 board tests the return circuit. The completed amplifier still needs a decision on where that circuit goes.</p>
    <h3 id="t05">T05 U5 has a 0.20 mm copper gap</h3>
    <p>Check the {link(TI+'lm7310.pdf#page=50','TI RPW0010A drawing')} against the {link(JLC,'2 oz pad spacing')}. The closest pads meet that nominal spacing exactly. The mask opens 0.040 mm beyond each pad. This leaves a narrower strip of mask between the openings.</p>{web}
    <p>The two numbers describe different features. Confirm the mask strip, copper limits and registration with the shop. Rejoin four corner shapes to count ten distinct mask openings. The {link(TI+'lm7310.pdf#page=51','TI stencil example')} uses 0.100 mm. Check the 32 vias inside the copper area of U2 pad 33. Their holes miss both paste and mask openings. Confirm the via finish before release.</p>
    <details><summary>Compare the three other print proofs and stencils</summary>{silk(data,extra)}{paste(data,extra)}</details></section>
    <section id="method"><h2>What the file checks establish</h2>
    <p>KiCad 10.0.6 plotted 97 Gerbers from seven independent files. Gerbonara read the mask, paste, legend, outline and drill geometry. The copper headers, job records, common origins and layer counts agree. The outline comparison uses a 0.015 mm numerical allowance for curved edges. The maximum difference was 0.010097 mm. The independent drill reader flagged the G90 command after the header. Each drill file declared metric and absolute coordinates. The drill comparisons passed.</p>
    <p>The IPC-D-356 comparison checks record counts. The R605 check also reads its two contact nets. It does not establish full schematic parity. The geometry checks do not prove insulation, thermal behavior, shutdown response or physical fit. No files were sent for manufacture.</p>
    <div class="actions">{link('evidence/production.json','Inspection data')}{link('evidence/drc.json','KiCad results')}{link('fit.html','Fit checks')}{link('harness.html','Harness')}{link(SOURCE,'GerberFiles review')}</div></section>'''
TERMS={'Gerber':'An artwork file for one layer or the board profile.','Mask':'An insulating coating over selected copper. A mask opening exposes a contact.','Print proof':'A temporary ink layer plotted from a modified copy. The board file stays unchanged.','Plated':'A drilled hole with conductive plating on its wall.','Annular ring':'Copper remaining around a plated hole.','Stencil':'A sheet with openings to deposit solder paste.','Via':'A plated electrical connection between board layers.','IPC-D-356':'A file format for electrical test records.','G90':'A command that selects absolute drill coordinates.','Registration':'How accurately a hole, image or layer lines up with its intended position.','2 oz':'A copper weight per square foot. These designs specify 0.070 mm outer copper.'}
