"""Show the cabinet size trials alongside the drawings behind the new power solids."""
from base import *
from catalog import read
from hashlib import sha256

def picture(key,label):
    return f'<a class="partcard" href="view/hardware.html#{key}"><img src="evidence/{key}-view.webp" alt=""><span><b>{esc(label)} ↗</b><small>Open 3D model</small></span></a>'
def rise(row,title):
    # Scale only the vertical dimensions. Show the maximum case and longest pins.
    seat=250-5*row['seat'];top=seat-110;bottom=seat+22.5
    lines=''.join(f'<path d="M {x} {seat} v 22.5" stroke="#8596a1" stroke-width="6"/>'for x in [73,226])
    return f'''<svg xmlns="http://www.w3.org/2000/svg" style="width:100%" viewBox="0 0 365 285" role="img" aria-label="{esc(title)}. Upper space {row['above']} mm. Lower space {row['below']} mm.">
    <text x="16" y="24" font-size="16" font-weight="700">{esc(title)}</text>
    <rect x="16" y="50" width="268" height="200" fill="#e7f2f5"/>
    <path d="M16 50 H301 M16 250 H301" stroke="#547482" stroke-width="2"/>
    <rect x="44" y="{top}" width="208" height="110" rx="5" fill="#263643"/>{lines}
    <text x="148" y="{top+53}" text-anchor="middle" fill="#f7f6f4" font-size="16" font-weight="700">IRM-10-5</text>
    <text x="148" y="{top+78}" text-anchor="middle" fill="#98d4e1" font-size="14">22 mm max</text>
    <path d="M34 {seat} H276" stroke="#dc6f35" stroke-width="2" stroke-dasharray="5 3"/>
    <path d="M254 {top} H300 V50 M230 {bottom} H300 V250" fill="none" stroke="#11646d" stroke-width="1.5"/>
    <g fill="#105a61" font-size="16" font-weight="700"><text x="307" y="{(top+50)/2+5}">{row['above']:g}</text>
    <text x="307" y="{(bottom+250)/2+5}">{row['below']:g}</text></g>
    <text x="16" y="276" fill="#943807" font-size="14">Case base at {row['seat']:g} mm</text></svg>'''
def pilot(q,docs):
    tests=q['rows']['A']['tests']
    assert q['rows']['B']['tests'][4]['minimum']==tests[4]['minimum']==6.4
    assert len(tests)==7 and tests[1]['below']==1.5
    rows=[[f"{v['seat']:g}",f"{v['below']:+g}",f"{v['above']:+g}",'Inside'if v['inside']else'Outside']for v in tests]
    return f'''<section id="pilots"><div class="eyebrow">08 &nbsp; / &nbsp; T06 supplies</div>
    <h2>Leave room below the pilot supply pins</h2>
    <div class="trio">{picture('IRM','MEAN WELL IRM-10-5')}{picture('MGJ','Murata MGJ2D051505SC')}{picture('F215','Littelfuse 215 cartridge')}</div>
    <div class="split"><div class="card">{rise(tests[1],'Original bay · mm')}</div><div class="card">{rise(tests[4],'Raised support trial · mm')}</div></div>
    <p>Read the vertical dimensions only. The orange line marks the bottom of the supply case. Both bays are 40 mm high. The drawing omits the board, mounting hardware, barriers and wires.</p>
    <div class="split"><div><h3>Check both bays</h3>
    <p>Use the <a href="{docs['IRM']['url']}#page=3">MEAN WELL case drawing</a>. The existing 22.5 mm allowance covers the case. The pins extend below it. A 22 mm case and 4.5 mm pins use 26.5 mm in all. The two pin rows are 38.5 mm apart. The AC and DC pin spacings are 10.75 and 8 mm.</p>
    <p>Raise the case base from 6 to 11.6 mm in this trial. A 10 mm support below a 1.6 mm board gives this height. The shortest 2.5 mm pin leaves only 0.9 mm beyond that board before tolerances. Verify seating, lead finish and the solder joint.</p>
    {math(r'11.6-4.5=7.1\quad 40-11.6-22=6.4~\mathrm{mm}')}
    <p>The two vertical spaces are equal at an 11.25 mm base height. The 11.6 mm trial uses a simple stack for comparison. The nearest other space is the fuse holder allowance at 7.85 mm. This is a mechanical gap.</p></div>
    <div><h3>Compare seven heights in each bay</h3>{table(['Base, mm','Below, mm','Above, mm','Case and pins'],rows)}
    <p>The 4 and 18.5 mm cases test the two failure directions. The trial keeps the original 100 × 65 × 40 mm bay boundaries. The second bay faces a different direction.</p></div></div>
    <details class="card"><summary>Check the other T06 parts and the remaining limits</summary>
    <p>The <a href="{docs['F215']['url']}">Littelfuse cartridge drawing</a> gives a maximum of 20.5 × 5.3 mm. The 315 mA example has two 5.1 ±0.6 mm end caps. The holder, access path and fault behavior remain open.</p>
    <p>The <a href="{docs['MGJ']['url']}#page=9">Murata example</a> uses five flat pins on a 2.54 mm grid. Positions 3 and 4 are absent. The case can reach 19.65 × 10.05 × 12.65 mm. Allow 17.25 mm total height with the longest pins. The model uses the midpoints of the two position ranges. The four driver supplies have no assigned mounting locations.</p>
    <p>Keep both bays on hold. The <a href="../../revision-b/sequence-protection/start-slew/supervisor/duplex/ride/surge/inhibit/pilot/index.html">T06 study</a> estimates up to 18.96 W across both pilot circuits. The model does not establish airflow, isolation, shutdown performance or the layout of the remaining hardware.</p></details></section>'''
def screen(s,docs):
    choice=s['cases'][s['preferred']]
    boxes=choice['boxes']
    rows=[[k,t['axis'],f"{t['shift']:+g}",' × '.join(f'{b-a:g}'for a,b in zip(t['reservation'][:3],t['reservation'][3:]))]for k,t in boxes.items()]
    trials=[[f"{c['edge_mm']:g}",'Shifted'if c['shifts']else'Original',f"{c['minimum']:g}",', '.join(c['reduced'])or'None']for c in s['cases']]
    assert choice['checks']==2694 and choice['speaker_checks']==1568 and choice['pass_geometry']
    assert s['check']['includes_wiring']==False and s['normal_room']==.7
    return f'''<section id="screen"><div class="eyebrow">09 &nbsp; / &nbsp; Screen and preamp</div>
    <h2>Give the four resistor bodies 1 mm on each side</h2>
    <div class="split"><div>{picture('HSA','TE CGS HSA50')}
    <p>The <a href="{docs['HSA']['url']}#page=4">TE case drawing</a> covers the three 1.8 kΩ and one 1.5 kΩ trial resistors. The maximum width is 30 mm. The diagonal mounting holes have a 39.7 × 21.4 mm center spacing. Each spacing allows ±0.3 mm. The hole diameter is 3.3 ±0.2 mm.</p>
    <p>Keep the 383 mm cabinet. Set aside 32 mm for each 30 mm body. Leave S51 centered. Move S52 up 1 mm. Move S53 right and S54 left by 1 mm as seen from the rear.</p></div>
    <div><h3>Compare the proposed spaces</h3>{table(['Part','Axis','Move, mm','X × Y × Z, mm'],rows)}
    <p>Each 82 mm length leaves 4.75 mm per end beyond the modeled terminals. Each 20 mm depth leaves 3 mm behind a 17 mm body. A trial 2 mm plate and 0.3 mm interface consume 2.3 mm of that depth. The centered position leaves 1.5 mm behind the body. Move it at least 0.8 mm toward the opposite face for this stack.</p>
    {math(r'20-17-2-0.3=0.7~\mathrm{mm}')}
    <p>Check the heat sink, tab insulation, terminal bends and tool access. Keep the <a href="../../revision-b/screen.html">electrical and thermal review</a> open.</p></div></div>
    <details class="card"><summary>Compare the six placement trials</summary>
    {table(['Per side, mm','Centers','Smallest gap, mm','Below 5 mm'],trials)}
    <p>Each test keeps the original 1 mm placement allowance outside the reserved spaces. The 1 mm shifted case passes 2,694 cabinet comparisons and 1,568 speaker checks. All 70 bare removal paths passed, including 2,415 path comparisons. Disconnects and wire removal remain open.</p>
    <p>The shifted 1.25 mm case reduces three gaps below the 5 mm cabinet target. These checks apply to unwired B1. Keep the reference layout and its rejected wiring separate from this trial. See the <a href="evidence/power_space.json">coordinates and failed cases</a>.</p></details></section>'''
def make():
    data=read('power_space')
    compact=BASE.parents[1]/'mechanical/compact'
    for path in [E/'chassis.json',BASE/'drawings/receipts.json',compact/'layout.json',compact/'trunks.json',compact/'evidence/fit.json']:
        assert data['inputs'][path.name]==sha256(path.read_bytes()).hexdigest()
    docs=read('receipts',BASE/'drawings')
    return pilot(data['pilot'],docs)+screen(data['screen'],docs)
