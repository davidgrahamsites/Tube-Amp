"""Builder's entry point. Report comparisons separately from build credit."""
from base import *
from run_sizes import section as quantity
from hashlib import sha256
from catalog import read,parts,BOARD

def make(data):
    checks=read('drc')['boards']
    native={'direct':'Main_P1','panel':'Panel_P1','power':'PowerControl_P1','reverb':'Reverb_B','return':'T05_Return','main':'Main_B'}
    assert len(checks)==7 and all(row['total']==row['unconnected']==row['excluded']==0 for row in checks.values())
    rows=[]
    for key,board in native.items():
        pp=parts(key);obj=json.loads((E/(key+'.js')).read_text().split(',',1)[1].rstrip(');\n'))['design']
        l,t,r,b=obj['limits'];size=f'{r-l:.2f}'.rstrip('0').rstrip('.')+' × '+f'{b-t:.2f}'.rstrip('0').rstrip('.')
        count=sum(v['kind']!='land'for v in pp.values())
        rows.append([link('view/index.html#'+key,BOARD[key]+' ↗'),size,str(obj['foil']),link('packages.html#'+key,f'{count} / {len(pp)}'),link('review/'+board+'.kicad_pcb','KiCad ↗')])
    p=read('chassis')['parts'];assert {'FX','MATR0206','HSA','IRM','MGJ','F215','CONV'}<=p.keys()
    assert len(read('models')['models'])+len(read('panel_cases'))==read('drc')['package_files']
    assert all(v['board']==sha256((BASE/'review'/(name+'.kicad_pcb')).read_bytes()).hexdigest() for name,v in checks.items())
    assert len(data['rows'])==740+132+12+len(p)
    assert read('allocation')['proposed']==dict(paths=80,cores=196,former_mm=24196.83)
    scene='''<div class="hero">
    <div class="copy"><span class="eyebrow">01 &nbsp; / &nbsp; Panel connection</span>
    <h1>Nine fewer <br>control cables</h1>
    <p>The four-board P1 trial adds one board for all ten controls. Main plugs directly into it. A separate three-pin plug carries the reverb control.</p>
    <div class="actions"><a class="dark" href="view/index.html#pair">Turn the assembly ↗</a><a class="action" href="#quantity">Compare 1, 5, 10 or 20 amps</a></div></div>
    <a class="figure" href="view/index.html#pair"><img alt="Blue Main board mated with the panel board and ten controls" src="evidence/pair.png"><span>MAIN P1 &nbsp; + &nbsp; PANEL P1 <b>3D ↗</b></span></a></div>
    <div class="stripe"><div><strong>27.8%</strong><span>Overall build · 5 of 18 steps</span></div><div><strong>707 / 707</strong><span>Mounted positions modeled</span></div><div><strong>4 boards</strong><span>One proposed P1 set</span></div><div><strong>0 released</strong><span>Fabrication on hold</span></div></div>'''
    pictures=''.join(f'<a href="view/hardware.html#{k}" class="partcard"><img src="evidence/{k}-view.webp" alt=""><span><b>{esc(cap)}</b><small>{esc(p[k]["name"])}</small></span></a>' for k,cap in [('T1','Power transformer'),('V56','Output tube'),('LRS','Auxiliary supply'),('SPK','Speaker trial'),('TANK','Spring tank'),('MATR0206','Mable transformer')])
    body=scene+f'''
    {quantity()}
    <section class="split"><div class="card"><div class="eyebrow">02 &nbsp; / &nbsp; Printed circuit boards</div>
    <h2>Read the board at the bench</h2><p>Open a board. Search for a part. Select <b>Show ID</b> to read the white print through the parts. Select a header. Use <b>Show plug</b> or <b>Lift plug</b>. The blue solder mask is the proposed finish.</p>
    <a class="boardcard" href="view/gallery.html"><img src="evidence/power.png" alt="Power and Control trial board with blue solder mask and white print"></a>
    <div class="actions"><a href="view/gallery.html" class="dark">All board views ↗</a><a href="view/index.html#power/J1112">Inspect J1112</a><a href="packages.html">Find a part</a></div></div>
    <div class="card"><div class="eyebrow">03 &nbsp; / &nbsp; Wiring decision</div><h2>Retire the old wire layout</h2>
    <p>The 154 paths in the old cabinet model were routing proposals. Do not use that layout to build an amplifier.</p>
    <div class="bars"><label>Old layout <b>154 paths</b></label><i><em style="width:100%"></em></i>
    <label>P1 control change <b>145 paths</b></label><i><em style="width:94.156%"></em></i>
    <label>Full proposal <b>74 paths</b></label><i><em style="width:48.052%"></em></i></div>
    <p>Only the first nine changes have trial board artwork. Removing another 71 paths will require new board and connector work. The replacement harness still needs a physical fit check.</p>
    <div class="actions"><a class="dark" href="harness.html">Review the harness ↗</a><a href="harness.html#keys">Try a wrong plug</a></div></div></section>
    <section><div class="eyebrow">04 &nbsp; / &nbsp; Chassis and harness</div><h2>Inspect {len(p)} hardware models</h2><p>Check <a href="coverage.html">573 B1 parts list entries</a>, <a href="coverage.html#changed">12 proposed changes</a> and <a href="coverage.html#open">35 open equipment groups</a>.</p>
    <p>Open a model to turn it. Select <b>Base</b> to see the underside. Use <b>Lift tube</b> to check the socket. Compare the Mable photo study with the reserved space. Check the <a href="fit.html#pilots">pilot supplies</a>, <a href="fit.html#screen">resistor positions</a>, <a href="fit.html#retainers">tube retainers</a> and <a href="fit.html#drivers">speaker options</a>.</p>
    <div class="partgrid">{pictures}</div><a href="view/hardware.html#TANK">All chassis parts, plugs and contacts ↗</a></section>
    <section class="split notes"><div><div class="eyebrow">05 &nbsp; / &nbsp; Native drawings</div>
    <h2>Four boards in the trial</h2><p>P1 uses Main P1, Panel P1, Power and Control P1, and Reverb B. The three-board B1 reference uses its earlier Main and Power boards plus Reverb B. The T05 return board is separate development hardware. Its final location remains open.</p><p>The seven KiCad checks cover four trial files, two earlier versions and one test file. All seven passed the stored board rules. None is approved for fabrication.</p>Counts show mounted bodies and total IDs. The Main P1 size includes the blade. The T05 board is a development carrier. Do not install both Main versions.</p>
    {table(['P1 board','Size in mm','Layers','Bodies / IDs','File'],rows[:4])}
    <details><summary>Two earlier layouts and a separate test board</summary>
    {table(['Other file','Size in mm','Layers','Bodies / IDs','File'],[rows[5],['Earlier Power','398 × 123','8','209 / 215',link('review/PowerControl_B.kicad_pcb','KiCad ↗')],rows[4]])}
    <p>Keep these files outside the P1 build count.</p></details><p>KiCad found zero errors, warnings or open connections. This check excludes schematic parity and high-voltage suitability.</p></div>
    <div><div class="eyebrow">06 &nbsp; / &nbsp; Outstanding work</div>
    <h2>Keep the build on hold</h2><p>Review Main C150, Power RV10, connector pin fit and the power device holes. Verify the card guides and anti-reversal key. Inspect the <a href="fit.html#seating">seven early stops</a> and <a href="fit.html#travel">J1109 removal space</a>. Check the actual plugs and cables. Verify heat, insulation and independent shutdown separately.</p>
    <div class="actions"><a class="dark" href="fit.html">Open the fit review ↗</a><a href="print.html">Artwork and placement checks</a><a href="evidence/drc.json">KiCad results</a></div>
    <h3>Progress basis</h3><p>Five of 18 build steps have sign-off. Five of 16 steps through fabrication review have sign-off. The wiring step remains open. Each comparison on this page is a design check. None adds physical test credit.</p><a href="../../../../plans/renegade-working-prototype/progress.html">Whole amplifier tracker ↗</a></div></section>'''
    return system('index','Assembly review',body,{'Blade':'An extension of the Main board. It carries the copper contact pads.',
                  'Solder mask':'The protective coating on the copper. Openings expose the pads.',
                  'Silkscreen':'Printed component IDs and assembly marks.',
                  'Path':'One old routing record. One path can have several conductors.',
                  'Header':'The fixed connector on a board. A harness plug mates with it.',
                  'Schematic parity':'Agreement between the connections in the drawing and those in the board file.'})
