"""Read the actual model checks, pose deltas and unresolved service conditions."""
from base import *
from catalog import read,natural
import seating,casework,power_parts,installation
def plugs():
    q=read('plug_space'); trial=read('power_fit')['placement'];case=read('power_case');attempt=read('placement_trials')
    proof=read('artwork');poses=read('poses')
    assert attempt['revised_hash']==proof['initial'] and proof['revised']==case['input']
    assert len(attempt['rejected'])==4 and len(poses['rows'])==58
    assert q['counts']==dict(body=9316,pair=640)and len(q['sites'])==58
    assert not q['flags'] and q['sites']['J1112']['nearby'][0]==[1.37,'Q201']
    assert all(not g['overlap']for f in q['fixtures'].values()for g in f.values())
    rows=[]
    for k,v in sorted(q['sites'].items(),key=lambda a:a[1]['nearby'][0]):
        n=v['nearby'][0];o=v['other'];label='Main' if v['board']=='main' else v['board'].title()
        rows.append([link('view/index.html#'+v['board']+'/'+k,k),label,link('view/hardware.html#'+v['part'],v['part']),
                     esc(v['row']),f'{n[1]} · {n[0]:.3f}',f'{o[0][1]} · {o[0][0]:.3f}'if o else '—',link('harness.html#'+k,'Pins')])
    near=rows[0][0];assert 'JC031'in near
    assert q['sites']['JC031']['nearby'][0]==[.375,'U301']
    assert poses['counts']=={'Hole centers':180,'Row pitch only':5}
    clear=case['pads']
    data=[['Old board','0.00','0.12',f"{clear['old_trace_axis']:.3f}",'Keep for comparison'],
          ['Move only','1.25','1.37',f"{clear['shifted_trace_axis']:.3f}",'Short to +15 V'],
          ['P1 with detour','1.25','1.37',f"{clear['revised_trace_axis']:.3f}",'Native rule check passed']]
    return f'''<section id="plugs"><div class="eyebrow">01 &nbsp; / &nbsp; Power P1</div><h2>Give J1112 room beside Q201</h2>
    <div class="split"><div><p>Keep the two-pin R234 connector at its board location. Move Q201 1.25 mm to the right. Reroute +15 V on inner layer 2. Leave the original board in the comparison set.</p>
    <p>The <a href="https://www.jst-mfg.com/product/pdf/eng/eVH.pdf#page=2">JST VHR-2N housing</a> has a nominal width of 7.86 mm. Its right edge falls at 321.33 mm. The <a href="https://www.onsemi.com/download/data-sheet/pdf/fqp30n06l-d.pdf#page=8">Q201 case</a> now starts at 322.70 mm in the model.</p>
    {math(r'g=322.70-321.33=1.37~\mathrm{mm}')}
    <div class="actions"><a class="dark" href="view/index.html#power/J1112">Locate J1112 ↗</a><a href="view/index.html#power/Q201">Locate Q201</a><a href="view/hardware.html#VH2">Inspect plug</a></div></div>
    <div><h3>Compare the trials</h3>{table(['Case','Move, mm','Body gap, mm','Copper gap, mm','Result'],data)}
    <p>The four moves without the detour were 1.00, 1.25, 1.375 and 1.50 mm. All four put ground pad 3 across the +15 V trace. The temporary folder also lacked paths to 137 library entries. The revised board used the complete library table.</p></div></div>
    <details class="card"><summary>Check the ground pad and +15 V trace</summary>
    <p>The new center of Q201 pin 3 is (324.80, 42.54) mm. The 0.8 mm trace now follows the line with coordinate sum 370.875 mm. Subtract the trace half-width and the oval pad projection from the perpendicular distance.</p>
    {math(r'p=\frac{1.905}{2}+\frac{2.000-1.905}{2\sqrt{2}}')}
    {math(r'g_{\rm Cu}=\frac{370.875-324.80-42.54}{\sqrt{2}}-0.40-p\approx1.114~\mathrm{mm}')}
    <p>With the old sum of 368.75 mm the gap was −0.389 mm at the moved position. The corrected trace returns to its old centerline at (319.75, 49.00) mm. The added length is {trial['added_15v_length']:.3f} mm. The board keeps the original net assignments.</p>
    <p><a href="evidence/placement_trials.json">Direct move failures</a> · <a href="evidence/power_case.json">Body and copper checks</a> · <a href="geometry/spacing.py">Trace change</a> · <a href="evidence/artwork.json">Artwork comparison</a></p></details>
    <h3>Compare the original centered boxes</h3><p>Across 57 earlier headers and J902, the study tested 9,316 plug-to-part boxes and 640 pairs of plugs on the same board. Those are different from the old cabinet cable pairs. No boxes overlapped. The smallest gap in this centered box trial is <b>0.375 mm between JC031 and U301</b>. The closest plug pair is JC032 and JC033 at 1.24 mm.</p>
    <div class="split"><div><h3>Inspect the plug beside U301</h3>
    <p>Use the 3.05 mm body limit in the <a href="https://www.ti.com/lit/ds/symlink/sn74lvc1g97.pdf#page=39">TI DBV0006A drawing</a>. Center the 4.50 mm <a href="https://www.jst-mfg.com/product/pdf/eng/ePH.pdf#page=2">PH housing</a> for this trial. Subtract their half lengths from the center spacing.</p>
    {math(r'g=(18.75-14.60)-(4.50+3.05)/2=0.375~\mathrm{mm}')}
    <p>The earlier case was 2.90 mm long. The new check loses 0.075 mm. If 0.25 mm of mold flash faces the plug, 0.125 mm remains before placement error. The box covers the whole height of the housing. Verify the real shoulder height and latch before moving copper.</p>
    <p>Use <b>Show plug</b> on JC031. Use <b>Lift plug</b> on J1112. The lifted view illustrates two positions. Check the <a href="#travel">movement limits</a>.</p></div>
    <div><a class="boardcard" href="view/index.html#power/JC031"><img src="evidence/JC031-seated.png" alt="JC031 trial housing beside the six-pin U301"></a>
    <div class="actions"><a href="view/index.html#power/JC031" class="dark">Inspect JC031</a><a href="view/index.html#power/U301">Inspect U301</a></div></div></div>
    <p>Check the center lines at 180 upright contact positions. For the five side-entry contacts at J1109 and J902, the comparison checks only the spacing along the row. It does not assign crimp pins. See the <a href="evidence/poses.json">registration record</a>.</p>
    <p>Four Power pin rows moved since the earlier drawing. This review uses the current hole centers at J1104, J1105, JP026 and JP027. At drawing depth the J902 side-entry shell reaches 1.35 mm past the board. See the <a href="#seating">stop study</a> for the position in the viewer. JR6 uses a conservative loose-plug height. J1109 uses the full 50.5 mm plug length before insertion.</p>
    <p class="warning">Use these boxes to find tight spots. Verify working voltage, pin fit, latch motion, heat, insulation, wire bends, tool access, removal and retention. This model gives no minimum safe clearance.</p>
    <details class="card"><summary>58 original housing boxes, sorted by the nearest part</summary>{table(['Header','Board','Plug','Placement','Nearest part, mm','Nearest plug, mm','Detail'],rows)}
    <p>The trial uses centered upright housings, except where a screw or latch offset is listed. A screw plug can overhang a low part. Check the region above the shoulder separately. The diagrams omit the conductors.</p>
    <p><a href="evidence/plug_space.json">Boxes and signed distances</a> · <a href="interfaces/envelopes.py">Calculation</a></p></details></section>'''
def holes():
    q=read('power_fit')
    checks=read('clearance');lib=read('library')
    row=[]
    for name in ['U5','U7','Q201']:
        f=q['refs'][name];t=f['trials'][4];a,b=f['section_max']
        row.append([link('packages.html#power-'+name,name),f'{a:.2f} × {b:.2f}',f"{f['width_over_corners']:.5f}",f"{t['min_gap']:.5f}",f"{t['ideal_ring_at_max_hole']:.4f}"])
    return f'''<section id="holes"><div class="eyebrow">02 &nbsp; / &nbsp; Through holes</div><h2>Check all nine power device holes</h2>
    <p>The trial uses 1.35 mm holes. The source has 1.10 mm holes. The largest U5 pin can span 1.12446 mm across its corners. One of six trial diameters met both project targets for all three devices.</p>
    {table(['Part','Maximum pin, mm','Diagonal, mm','Minimum gap, mm','Centered ring, mm'],row)}
    <div class="split"><div>{math(r'd=\sqrt{0.88^2+0.70^2}=1.12446~\mathrm{mm}')}
    {math(r'g=1.35-0.08-d=0.14554~\mathrm{mm}')}</div>
    <div>{math(r'r=\frac{1.905-1.35-0.13}{2}=0.2125~\mathrm{mm}')}
    <p>Assume the <a href="{q['source_url']}">supplier hole range</a> of −0.08 and +0.13 mm. The targets are 0.10 mm across the pin and 0.20 mm for a centered ring. Confirm the registration allowance and the actual stack.</p></div></div>
    <p><a href="https://www.st.com/resource/en/datasheet/l78.pdf#page=33">U5 drawing</a> · <a href="https://www.ti.com/lit/ds/symlink/lm79.pdf#page=13">U7 drawing</a> · <a href="https://www.onsemi.com/download/data-sheet/pdf/fqp30n06l-d.pdf#page=8">Q201 drawing</a> · <a href="evidence/power_fit.json">All six hole trials</a></p>
    <h3>Keep 43 connector rows on hold</h3>
    <p>All {checks["contacts"]:,} project pin checks passed at the modeled sizes. Of {lib["tested"]:,} library checks, {lib["tested"]-len(lib["suspects"]):,} passed. The other {len(lib["suspects"])} match the makers’ nominal drill guidance but still need a physical check. The Phoenix models include 94 square pins. Their ideal sharp corners exceed the modeled 1.40 mm hole by about 0.014 mm. The 32 JST points involve shoulder geometry at the board face.</p>
    <p>Panel P1 adds a separate check. All 46 pads have assignments. The rigid fit test passed 44. Inspect the two outer J902 shoulders at pins 1 and 3.</p>
    <p><a href="evidence/drills.json">Drill checks</a> · <a href="evidence/library.json">Library positions</a> · <a href="evidence/panel_fit.json">Panel fit</a></p></section>'''
def leads():
    return f'''<section id="lead"><div class="eyebrow">03 &nbsp; / &nbsp; Lead forming</div><h2>Hold C150 and RV10</h2>
    <div class="split"><div><h3>Main C150</h3><p>The <a href="https://www.yageogroup.com/component-documentation/download/specsheet/C322C220JDG5TA">22 pF drawing</a> guarantees a 7.00 mm lead. The modeled 12 mm spread requires 7.8013 mm per lead. The shortage is 0.8013 mm.</p>
    {math(r'x=(12-5.08)/2=3.46~\mathrm{mm}')}
    <p>Use a 1.30 mm rise, a 0.561 mm bend radius and the angle in radians. Include straight sections of 3.40 and 0.90 mm.</p>
    {math(r'\theta=\arctan(3.46/1.30)')}
    {math(r'L=3.40+\sqrt{3.46^2+1.30^2}+0.90')}
    {math(r'\quad{}+2(0.561)[\theta-2\tan(\theta/2)]\approx7.8013~\mathrm{mm}')}
    <p>The lead gap at the body is 4.57 mm from a 5.08 mm pitch and 0.51 mm leads. The project targets are 5.5 mm through air and 8 mm along the surface. A wider board pitch alone cannot fix the gap at the case.</p>
    <p><a href="view/index.html#direct/C150">Inspect C150</a> · <a href="https://www.vishay.com/docs/23115/561r564r.pdf">Alternate family to check</a></p></div>
    <div><h3>Power RV10</h3><p>The trial asks the first terminals to cover 6.35 mm from a 2.54 mm pitch. Keep the case, support and lead extensions on hold. Check the adjustment tool path and the insulation needed between the terminals.</p>
    <p>Also check the lead forms at C15, C22, C27, C28 and C440. The formed shapes show where the leads would have to go. Verify available length, bend radius and support separately.</p>
    <div class="actions"><a class="dark" href="view/index.html#power/RV10">Inspect RV10 ↗</a><a href="geometry/passives.py">Lead models</a></div>
    <h3>Board edges and tails</h3><p>The first tail study exceeded the cabinet allowances at seven positions. The P1 study uses 1.35 mm of tail below the board at those locations and 1.05 mm for panel control pins. Verify solder fill and trimming on actual parts.</p>
    <p><a href="evidence/stock.json">Initial fit failures</a> · <a href="evidence/body_fit.json">Installed size checks</a></p></div></div></section>'''
def scope():
    d=read('dimensions')
    import collections
    m=read('models');stats=collections.Counter(r['kind']for r in m['places'])
    assert len(d['families'])==124 and len(d['measured'])==275 and len(d['changed'])==114
    assert len(d['formed'])==83 and len(d['case_changes'])==83
    assert stats==dict(land=33,added=283,library=204,upgrade=220)
    assert read('library')['tested']==457
    assert sum(v['solids']for v in m['models'].values())==801
    assert read('clearance')['contacts']==1440 and not read('clearance')['missed']
    assert len(read('library')['suspects'])==126
    assert sum(t['all_pairs']for t in read('clearance')['sets'].values())==72145
    assert not read('body_fit')['fails']and read('body_fit')['pairs']==2694
    return f'''<section id="chips"><div class="eyebrow">04 &nbsp; / &nbsp; Drawing comparisons</div><h2>Read the package size from the part code</h2>
    <p>124 part numbers account for 401 positions in the original library review. The drawing checks changed 114 of 275 chip bodies. Another 161 matched their nominal dimensions. For 83 more positions, the comparison includes leads, the seating face and the complete STEP outline. The remaining 43 positions are connectors.</p>
    {table(['Positions','Evidence','Limit'],[[265,'Chip dimensions','Match nominal length, width and thickness.'],[10,'Murata GRM2195C1H103FA01D','The series code gives the 0.85 mm thickness. Confirm the exact limit.'],[43,'Connector drills','Follow the maker drill. Check actual pins.'],[83,'Formed packages','Match the full model dimensions, including terminals. Check bend, seating and molding allowances separately.']])}
    <h3>Compare three corrections</h3>
    <p>T05 C17 and C18 use <a href="https://www.fhcomp.com/en/product_page/?code=010100&amp;page=8">Fenghua 1812B684K251NT</a>. The thickness changed from 2.50 to 2.00 ±0.30 mm. Check <a href="packages.html#return-C17">C17</a> against that exact part number.</p>
    <p>T05 K1 through K4 use two Panasonic PhotoMOS relay types. The previous case stood 1.60 mm high. The new trial uses a 2.20 mm maximum body and a nominal 0.10 mm gap under it. Check 0.10 mm more for seating tolerance. See <a href="packages.html#return-K1">K1</a> and <a href="packages.html#return-K3">K3</a>.</p>
    <p>For 25 Samsung CL21B104KBCNNNC positions, the old body height was 1.25 mm. The corrected body uses 0.85 mm. T05 C148 uses a different part, CL10C222JB8NNNC. Its nominal size is 1.6 × 0.8 × 0.8 mm.</p>
    <p><a href="https://product.samsungsem.com/mlcc/CL21B104KBCNNN.do">Samsung CL21</a> · <a href="packages.html#return-C148">C148 source</a> · <a href="evidence/dimensions.json">Package comparisons</a> · <a href="drawings/receipts.json">Drawing register</a></p></section>
    <section id="scope"><div class="eyebrow">05 &nbsp; / &nbsp; Model coverage</div><h2>Count mounted parts and board features separately</h2>
    <div class="split"><div><p>Four reference boards have 740 IDs. Leave 18 mounting holes, seven wire pad pairs, six test pads, one copper junction and external R605 without a mounted body. The remaining 707 positions have models.</p>
    {math(r'740-33=707=283+220+204')}
    <p>The trial adds {stats["added"]} missing bodies and revises {stats["upgrade"]} existing bodies. It keeps {stats["library"]} library bodies. The project uses {len(m["models"])} board package files and two additional panel shapes. Repeated placements reuse the same file. All 72,145 original body pairs passed the box screen.</p>
    <p>All 740 references have a print location. The trial uses 1 mm text and a 0.16 mm stroke. Seventeen marks sit on the opposite face. Check readability after assembly and cleaning.</p>
    <p><a href="evidence/marks.json">Reference positions</a> · <a href="evidence/clearance.json">Original bodies</a> · <a href="evidence/power_case.json">Revised Power bodies</a></p></div>
    <div><h3>Panel and cabinet</h3><p>All 66 panel body pairs passed. The 383 mm cabinet trial passed 2,694 group comparisons. The blade clears the T05 carrier by 5.307 mm after moving the carrier down 9 mm and tilting Main by about 0.302°. The model includes a 0.20 mm Main lift. Check the support and assembly sequence.</p>
    <p>The blade uses an effective thickness of 1.6404 mm in the tilted study. The trial opening allows 1.78 mm. That leaves only 0.0698 mm on each face if centered. The earlier independent placements allowed 2 mm. A shared guide is necessary.</p>
    {math(r'(1.7800-1.6404)/2=0.0698~\mathrm{mm}')}
    <p>Check the 0.075 mm spare margin at the key cut. Confirm the selective contact pattern, plating, retention, isolation and alignment with the maker. The panel uses a proposed board-mount control. The original solder-lug version cannot drop into the panel holes.</p>
    <p><a href="view/index.html#pair">Joined boards</a> · <a href="evidence/cabinet.json">Cabinet cases</a> · <a href="evidence/body_fit.json">Tube and board spaces</a></p></div></div></section>'''
def loose():
    c=read('chassis')['parts']
    solids=sum(v['solids']for v in c.values())
    openings=sum(len(v['holes'])for v in c.values())
    assert len(c)==len(read('mesh')['triangles']) and solids==sum(len(v['colors'])for v in c.values())
    assert all(not v['intersections']for v in c.values())
    return f'''<section id="loose"><div class="eyebrow">06 &nbsp; / &nbsp; Loose parts</div><h2>Separate a solid model from a measured part</h2>
    <p>FreeCAD reopened {len(c)} files with {solids} solids. The files include 17 housings and six crimp contacts. The {openings} opening checks include 59 plug cavities and eight speaker slots. They do not establish pin engagement, pull force or tank mounting geometry.</p>
    <div class="trio"><div class="card"><h3>Spring tank</h3><p>The received Mable M8EB2C1B measures 149.5 × 60 × 36.5 mm. Two photos show the sockets and springs. Check the hole pattern and jack centers separately.</p><a href="view/hardware.html#TANK">Turn the tank ↗</a></div>
    <div class="card"><h3>Speaker trial</h3><p>The FaitalPRO 8FE200 drawing gives a 209.2 mm outer diameter and 89 mm depth. The trial uses eight radial slots on a 196.9 mm circle. Check terminals, gasket and travel on the actual speaker.</p><a href="view/hardware.html#SPK">Turn the speaker ↗</a></div>
    <div class="card"><h3>Effects transformer</h3><p>Use the photo study for shape only. Check the 80 × 63 × 68 mm reservation separately. The electrical test did not establish any dimensions.</p><a href="#casework">Compare the two views ↗</a></div></div>
    <h3>Keep unconfirmed hardware out of the drill plan</h3>
    <p>The VTB8-ST socket uses a 40 mm hole spacing. The 47 mm label on the EL34 retainer does not establish its hole pattern. Confirm the mounting method and the installed height. Get the remaining switch, pilot support and protection hardware drawings before adding installation holes.</p>
    <p>The current cabinet trial uses the LRS-75-24. The earlier purchasing list named an LRS-50-24. Keep the two versions separate. The casing model does not establish cooling, surge protection, mains safety or load capability.</p>
    <p><a href="view/hardware.html#V56">Tube and socket</a> · <a href="https://mableaudio.com/en/products.asp?sid=37">Retainer listing</a> · <a href="view/hardware.html#LRS">Current supply</a> · <a href="evidence/chassis.json">Part evidence</a></p></section>'''
def make():
    lead=heading('Mechanical review','Check the fit','Use these dimensions to review the trial. The study does not approve the amplifier for fabrication, wiring or power.')
    nav='<nav class="tabs">'+''.join(link('#'+k,v)for k,v in [('plugs','Plug space'),('seating','Plug stops'),('travel','Removal'),('holes','Pin fit'),('lead','Lead length'),('chips','Chip sizes'),('scope','Coverage'),('loose','Loose parts'),('casework','Case sizes'),('pilots','Pilot supplies'),('screen','Resistors'),('retainers','Retainers'),('devices','Switches'),('drivers','Speakers')])+'</nav>'
    return system('fit','Fit review',lead+nav+plugs()+seating.report()+seating.travel()+holes()+leads()+scope()+loose()+casework.make()+power_parts.make()+installation.make(),
        {'Gap':'The distance between the modeled surfaces. A negative result means overlap.',
         'Pilot supply':'A small supply for a protection channel. It is separate from the front panel lamp.',
         'Contactor':'An electrically operated switch for a power circuit.',
         'Baffle':'The cabinet panel that supports the speaker.',
         'Stack':'The total thickness of the core plates.',
         'EI core':'A transformer core built from E-shaped and I-shaped plates.',
         'Rib':'A narrow strip of solid material between cavities in a header.',
         'Section':'A slice through the models in the same plane.',
         'Stop':'The first contact in the displayed geometry. It does not confirm the insertion depth.',
         'Pitch':'The center-to-center distance between adjacent pins or holes.',
         'Ring':'The copper left around a drilled hole.',
         'Envelope':'A box around the modeled part. An empty space between boxes does not establish access.',
         'Nominal':'The stated reference size before manufacturing variation.',
         'Datum':'The reference surface or point for a dimension.',
         'DRC':'Design rule check. KiCad tests board geometry and connectivity against the configured rules.',
         'Creepage':'The shortest distance along an insulating surface between conductors.'})
