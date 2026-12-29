"""Present plug positions, interference evidence and limitations in the board viewer and report."""
from base import *
from catalog import read,natural
from hashlib import sha256

def checked(key):
    obj=read(key)
    for stem,digest in obj.get('inputs',obj.get('sources',{})).items():
        file=E/(stem if '.' in stem else stem+'.json')
        assert sha256(file.read_bytes()).hexdigest()==digest,(key,file)
    return obj

def limits(k,r,t):
    if k=='J1109':return 'Loose housing only. A 23 mm pull hits J1106. The lifted view moves 6 mm out, then 30 mm up. Check the cable and actual engagement.'
    if k=='JR6':return 'Loose housing only. Verify the lock ramp and actual insertion depth.'
    if t['first']:
        name='guide ribs' if r['part'].startswith('PH') else 'header floor'
        more=' It extends 3.22 mm past the board.'if k=='J902'else ''
        return f"Model stops {t['first']:.2f} mm short at the {name}."+more+' Check the real socket.'
    if k=='J1112':return 'Check the R234 lead exit and latch. Verify the heat sink location.'
    return 'Trial fit only. Check the latch, contacts and cable exit.'

def display():
    rows=checked('poses')['rows']
    study=checked('mating');exitcase=checked('loose')
    screen=checked('travel');motion=checked('withdrawal')
    assert not study['neighbors'] and len(study['headers'])==7 and study['noise']==['J1109']
    assert len(screen['flags'])==13 and motion['counts']==dict(clear=15,overlap=2)
    assert {t.split('/')[0]for t in motion['rows']}==set(screen['flags'])
    assert set(rows)==set(study['rows'])
    for ref,q in rows.items():
        t=study['rows'][ref]
        q.update(first=t['first'],solid=t['view']['closest'][:2],loose=t['unseated'],limit=limits(ref,q,t),rise=0)
        if ref=='J1109':q.update(pull=float(exitcase['chosen']),rise=exitcase['additional_height_mm'])
        x,y,z,u,v,w=t['display_box']
        q['visible']=[x,z,-v,u,w,-y]
        q['lifted']=[round(value+q['pull']*q['axes'][2][i%3]+(q['rise'] if i%3==1 else 0),5)
                     for i,value in enumerate(q['bounds'])]
        if ref=='J1109':
            cap=exitcase['trials'][exitcase['chosen']]['rise']
            assert q['lifted'][:1]+q['lifted'][2:]==[cap[i]for i in (0,1,3,5,4)]
    return rows

def paths(section):
    return ''.join('<path fill-rule="evenodd" d="'+
        ' '.join('M'+' L'.join(f'{u:g} {v:g}'for u,v in wire)+' Z'for wire in part)+'"/>'for part in section)
def drawing():
    section=checked('sections')
    assert section['ref']=='JC031'
    steps=(('0','Drawing position'),('0.65','At the floor'),('1.87','At the rib'))
    controls='';plates=''
    for i,(height,title)in enumerate(steps):
        item=section['trials'][height]
        controls+=f'<input type="radio" id="cut{i}" name="rib" {"checked" if i==0 else ""}><label for="cut{i}">{title}</label>'
        legend='Overlap at the rib' if item['common']else 'First contact at the rib'
        desc=f'{title}. JC031 in section at {float(height):.2f} mm above the drawing position. {legend}.'
        plates+=f'''<div class="cross plane{i}"><svg role="img" aria-label="{esc(desc)}" viewBox="0 0 410 305" xmlns="http://www.w3.org/2000/svg">
        <g transform="translate(164 262) scale(25 -25)">
        <path fill="#e1e8ec" d="M-3.2 0H4.3V-0.6H-3.2Z"/>
        <g fill="#254463" stroke="#0c2840" stroke-width=".028">{paths(section['header'])}</g>
        <g fill="#63c4d2" stroke="#187b88" stroke-width=".028">{paths(item['plug'])}</g>
        <g fill="#ea4722" stroke="#a92c0b" stroke-width=".028">{paths(item['common'])}</g>
        <path d="M-2.9 0h-.23v10h.23 M-3.13 2h.18M-3.13 4h.18M-3.13 6h.18M-3.13 8h.18" fill="none" stroke="#536879" stroke-width=".036"/>
        </g>
        <g font-size="12" font-family="monospace" fill="#284156" text-anchor="end">
        {''.join(f'<text x="76" y="{266-25*k}">{k}</text>'for k in range(0,11,2))}<text x="76" y="291">mm</text></g>
        <g font-family="system-ui,sans-serif" font-size="13" font-weight="600">
        <path d="M213 169l46 -26h18" stroke="#b93b16" stroke-width="1.45" fill="none"/>
        <circle r="4" cx="214" cy="169" fill="#c23409" stroke="white"/>
        <text x="282" y="147" fill="#a53211">Guide rib</text>
        <text x="178" y="250" text-anchor="middle" fill="white">Header</text>
        <text x="178" y="{round(124-float(height)*25)}" text-anchor="middle" fill="#103249">Plug</text>
        <text x="179" y="296" text-anchor="middle" fill="#42556b">Power P1</text>
        <text x="274" y="44" fill="#18374d">+{float(height):.2f} mm</text>
        </g></svg><div>{legend}</div></div>'''
    return f'''<div class="card sectioncut"><div class="eyebrow">JC031 &nbsp; / &nbsp; Section between pins</div>
        <fieldset><legend>Compare three plug positions</legend>{controls}{plates}</fieldset>
        <p>The orange area shows the overlap. The cut passes between the pins. It misses the steps under each pin.</p></div>'''

def report():
    rows=display()
    study=read('mating');before=read('trial_overlap')
    assert before['overlap_count']==57 and study['tested']==9316 and study['paired']==640 and study['exact']==108
    assert study['display_tests']==study['pair_tests']==[[1.24,0,'JC032','JC033']]
    assert min((r['solid'][0],k,r['solid'][1])for k,r in rows.items())==(.72211,'JP027','J1104')
    assert rows['JC031']['solid']==[1.25,'C301']and rows['JC031']['near']==[.925,'U301']
    assert rows['J902']['visible'][3]==263.22
    def ref(k):
        return link('view/index.html#'+rows[k]['board']+'/'+k,k)
    records=[]
    for k in sorted(rows,key=lambda k:(-rows[k]['first'],-int(rows[k]['loose']),rows[k]['solid'][0])):
        r=rows[k];distance,name=r['solid'];v=study['rows'][k]['mate'][1]
        label=(f"{r['first']:.2f} mm short"if r['first']else 'Loose only'if r['loose']else 'Trial depth')
        records.append([ref(k),esc(r['name']),label,f'{v:.5f}',f'{name} · {distance:.3f}',link('harness.html#'+k,'Pins')])
    return f'''<section id="seating"><div class="eyebrow">01A &nbsp; / &nbsp; Mating checks</div><h2>Seven plug models stop early</h2>
    <p>Use the stops to find questions for the sample check. The dimensions come from drawings. The internal shapes include estimates. Do not change the actual plugs or their headers to match these shapes.</p>
    <div class="split"><div>{drawing()}</div><div>
    <h3>Check the guide ribs</h3><p>Six <a href="https://www.jst-mfg.com/product/pdf/eng/ePH.pdf#page=2">JST PH</a> models hit the ribs. Use the three section views to compare {ref('JC031')} with the end of the rib. The other five locations are {', '.join(ref(k)for k in ('JC023','JC025','JR3','JR7','J902'))}.</p>
    <p>The housing is 6.85 mm high. Its modeled nose starts at 1.15 mm. A 0.65 mm lift clears the bottom wall. The full wall still touches the guide rib. The rib ends at 3.70 mm. The assumed step is 0.68 mm high.</p>
    {math(r'8.00-(6.35+0.50)=1.15~\mathrm{mm}')}
    {math(r'3.70-(1.15+0.68)=1.87~\mathrm{mm}')}
    <p>The same distance applies along the side entry at J902. Its overhang changes from 1.35 mm at the drawing position to <b>3.22 mm</b> at the modeled stop.</p>
    <p>At {ref('JR2')} the <a href="https://www.jst-mfg.com/product/pdf/eng/eEH.pdf#page=2">JST EH</a> model stops 0.10 mm early. The header floor in the library sits 1.10 mm above the board.</p>
    {math(r'1.10-[8.10-(6.50+0.60)]=0.10~\mathrm{mm}')}
    <p>All seven stops show overlap 0.01 mm farther in. All show a gap 0.01 mm farther out.</p></div></div>
    <div class="split"><div><h3>Compare the two assumptions</h3>
    <p>The earlier centered box left 0.375 mm between JC031 and U301. An assumed 0.55 mm offset moves the box away from U301. That gives 0.925 mm. The stepped housing makes C301 the closest solid at 1.25 mm. Keep the centered case for review.</p>
    <p>Across all 58 plug positions, the closest <b>other</b> part is J1104. Its gap to {ref('JP027')} is 0.56648 mm between boxes and 0.72211 mm between modeled surfaces. Neither figure sets an electrical limit.</p>
    <div class="actions"><a class="dark" href="view/index.html#power/JC031">Inspect JC031 ↗</a><a href="view/index.html#panel/J902">Inspect J902</a></div></div>
    <div><h3>Check the model limits</h3><p>The first models overlapped their headers in 57 of 58 cases. After revising the noses and offsets, seven overlaps exceed 0.00010 mm³. Two positions use loose projections only. The other 49 use trial depths. All 58 require actual fit checks.</p>
    <p>{ref('J1109')} has a residual volume of 0.00009 mm³ at its opening. Keep it in the record. {ref('JR6')} lacks a confirmed insertion depth. The stepped 3.76 mm crown on the Phoenix screw plugs and the 8.40 mm nose on JC021 are assumptions.</p>
    <p>FreeCAD screened 9,316 neighboring part pairs. It measured 108 pairs directly after it checked the distances between boxes. None of the other parts overlapped. The nearest two plug solids were JC032 and JC033 at 1.24 mm.</p></div></div>
    <details class="card"><summary>58 positions with the plug drawn at the stop or trial depth</summary>
    <p>The volume column uses the original drawing depth for the new profiles. The distance column uses the position shown in the viewer. A loose projection gives no insertion result.</p>
    {table(['Header','Housing','Shown position','Overlap, mm³','Other part, mm','Detail'],records)}
    <p><a href="evidence/trial_overlap.json">Earlier shapes</a> · <a href="evidence/mating.json">Current solid tests</a> · <a href="evidence/sections.json">Section geometry</a> · <a href="interfaces/mating.py">Calculation</a></p></details></section>'''

def travel():
    q=read('withdrawal');step=read('loose')
    assert q['J1109']['plugs']['8.9']==[0,0]and q['J1109']['plugs']['9'][1]>0
    assert step['chosen']=='6'and step['additional_height_mm']==30
    options=[]
    for key,row in sorted(step['trials'].items()):
        a=row['test']['out'];b=row['test']['up']
        options.append([key+' mm',f"{a['plugs']['nearest'][0]:.2f}",f"{b['parts_with_header']['nearest'][0]:.2f}",'Viewer'if key=='6'else 'Comparison'])
    return f'''<section id="travel"><div class="eyebrow">01B &nbsp; / &nbsp; Removal space</div>
    <h2>Keep the loose plug clear of J1106</h2>
    <div class="split"><div><p>The earlier viewer moved the loose <a href="view/hardware.html#PC2">1149095 plug</a> another 23 mm straight back. It passed through both the plug and the header at J1106. The first plug contact occurs after 8.90 mm. At 9.00 mm the two plug models overlap.</p>
    <p>In the revised viewer, the loose body starts outside J1109. It moves 6 mm out and 30 mm up between views. That leaves 2.90 mm to the J1106 plug. The upward move clears the J1109 header by 6 mm.</p>
    {math(r'8.90-6.00=2.90~\mathrm{mm}')}
    <p>This study starts with a loose plug. The cable, release, insulation, enclosure, other boards and hands are absent. Keep the order of removal open. The actual cable could require J1106 to come out first.</p></div>
    <div><a class="boardcard" href="view/index.html#power/J1109"><img src="evidence/J1109-lifted.png" alt="Loose J1109 plug shown above Power after the two movements"></a>
    <div class="actions"><a href="view/index.html#power/J1109" class="dark">Inspect J1109 ↗</a><a href="view/index.html#power/J1106">Inspect J1106</a></div></div></div>
    <details class="card"><summary>Compare the movement checks</summary>
    {table(['First move','J1106 plug gap, mm','J1109 gap on lift, mm','Use'],options)}
    <p>Start at each of the 58 displayed positions. Move one plug. Hold its neighbors still. Check 9,316 nearby parts and 1,280 plug comparisons in both directions. Check 662 guide positions for Panel P1 and 58 for the full proposal. Skip a plug’s own header for the straight pull.</p>
    <p>Thirteen paths produced 17 box warnings. The solids cleared 15 cases. The other two involved J1109 and J1106. The guide checks use the full block envelope. They do not model a moving key or prove that the guide prevents electrical contact.</p>
    <p>For each flagged interval, measure the separation at the midpoint. Subtract half the travel and 0.0001 mm for numerical error. A positive answer bounds the gap through the interval. Split a doubtful interval and repeat. A common volume shows a collision in the model.</p>
    {math(r'g_{\min}\ge d_{\rm mid}-\Delta x/2-0.0001~\mathrm{mm}')}
    <p><a href="evidence/travel.json">Box checks</a> · <a href="evidence/withdrawal.json">Solid checks</a> · <a href="evidence/loose.json">Two movements</a> · <a href="interfaces/withdrawal.py">Calculation</a></p></details></section>'''
