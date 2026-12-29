"""Explain measured STEP features, the cabinet reference and each assumed size."""
from base import *
from catalog import read,track
from power_parts import picture
from hashlib import sha256

def retainer(q,src):
    assert len(q['cases'])==2 and q['shape_pairs']==407 and q['max_overlap_mm3']==0
    assert q['installation']['V5']['gaps']==q['installation']['V6']['gaps']==[.5,2.1,1.88,.5,2.1,3.72]
    assert q['cases'][0]['probe_overlap']==[0,0] and min(q['cases'][1]['probe_overlap'])>0
    return f'''<section id="retainers"><div class="eyebrow">10 &nbsp; / &nbsp; V5 and V6</div>
    <h2>Check the retainer against the socket</h2>
    <div class="split"><div><a href="view/hardware.html#CLIP" class="boardcard"><img src="evidence/CLIP-view.webp" alt="Trial retainer with two springs over the EL34"></a>
    <div class="actions"><a class="dark" href="view/hardware.html#CLIP">Turn the clip ↗</a><a href="view/hardware.html#V56">Lift the tube</a></div>
    <p>Select <b>Clip only</b> to hide the tube. Select <b>Show tube</b> to put it back. The separate STEP file contains the trial retainer. It shares the EL34 seating plane.</p></div>
    <div><h3>Separate the socket size from the product name</h3>
    <p>The <a href="{esc(src['ELclip']['url'])}">Mable photos</a> show the ring, two curved fingers, feet and springs. The EL34R-47MM name gives no confirmed mounting pitch. The <a href="{esc(track(src['vtb8'])[0])}">VTB8-ST socket</a> has 40 mm centers.</p>
    <p>Try 40 mm centers on the clip. Both 3 mm test pins pass the trial feet and socket slots. None of the 407 clip and tube assembly solid pairs overlap. The full stack, including the socket terminals, measures 121.4 mm. The 50 mm socket saddle leaves only 0.5 mm on each side of the 51 mm space.</p>
    <p>Try 47 mm instead. Both test pins hit the socket bracket. With the same 7.6 mm feet, the hypothetical span exceeds the space by 3.6 mm.</p>
    {math(r'47+7.6-51=3.6~\mathrm{mm}')}
    <p><b>Keep the clip open.</b> Confirm the installed foot spacing, foot width, height, glass contact, spring force, heat and removal. The assumed coil turns do not define a spring rate. See <a href="evidence/clip_fit.json">both cases</a> and the <a href="hardware/retainer.py">shape assumptions</a>.</p></div></div></section>'''

def switches(t,src):
    assert t['selector']['spare']==[.25,5.3,5,.25,12,5]
    rows=[]
    for k,d in sorted(t['contactors'].items()):
        rows.append([k,' × '.join(f'{v:g}'for v in d['volume']),' / '.join(f'{v:g}'for v in d['spare'][:3])])
    assert len(rows)==2
    return f'''<section id="devices"><div class="eyebrow">11 &nbsp; / &nbsp; Power entry</div>
    <h2>Check the switches before adding wire</h2>
    <div class="split"><div>{picture('CA10','Eight-stage selector')}
    <h3>CA10 A372-600 E</h3><p>The <a href="{esc(track(src['CA10'])[0])}">panel drawing</a> shows four 5 mm openings on a 36 mm square and an 8 mm center opening. The maximum panel thickness is 4 mm. This model shows a separate 2 mm plate, eight switch stages and a rear flange.</p>
    {math(r'98.2+4.5=102.7~\mathrm{mm}')}
    <p>The body projects 102.7 mm behind the panel. The rear allowance is 5.3 mm. The front allowance falls from 14 to 12 mm after the trial panel. The 48 mm face leaves 0.25 mm per side. Confirm the handle, guard, travel and termination space.</p>
    <p>Keep the <a href="../../simulation/main-supply-review.html">selector fault review</a> open. The model omits the wiring and contact schedule.</p></div>
    <div>{picture('LP1K','T1 contactors')}
    <h3>LP1K0901BD</h3>
    <p>The two T1 contactors have different orientations. The <a href="{esc(track(src['LP1K'])[0])}">product dimensions</a> give a 45 × 58 × 57 mm body. The <a href="{esc(track(src['LPplate'])[0])}">family drawing</a> shows a 35 × 50 mm pattern for 4 mm screws. The 4.4 mm bore is an assumption.</p>
    {table(['T1 part','Body X × Y × Z, mm','Room per side X / Y / Z, mm'],rows)}
    <p>The narrowest allowance is 0.5 mm per side. Only 6 mm total remains in the depth direction. An extra 31 mm front contact block would exceed that space by 25 mm. No such block is included.</p>
    <p>Confirm orientation, coil terminals, insulation, stroke and tool access. These K1 and K2 names identify the T1 contactors in the cabinet study. The signal relays have separate functions.</p></div></div></section>'''

def drivers(d,src):
    assert d['jensen']['flags']==31 and d['faital']['flags']==0
    assert d['eminence']['projection_6']==[102.5,115.2] and d['eminence']['deficit']==.88
    return f'''<section id="drivers"><div class="eyebrow">12 &nbsp; / &nbsp; Speaker options</div>
    <h2>Compare the mounting planes</h2>
    <p>Keep one speaker position. The four views show competing cases. No speaker or cabinet change has approval.</p>
    <div class="partgrid">{picture('SPK','8-inch FaitalPRO')}{picture('RC96','Eminence · current')}{picture('RC109','Eminence · earlier')}{picture('JET','10-inch Jensen')}</div>
    {table(['Model','Frame diameter, mm','Bolt circle, mm','Depth reference, mm'],[
      [link('view/hardware.html#SPK','FaitalPRO 8FE200'),209.2,196.9,'89 overall from the front rim'],
      [link('view/hardware.html#RC96','Eminence Ragin Cajun'),256.8,243.8,'96.5 published depth'],
      [link('view/hardware.html#RC109','Eminence Ragin Cajun'),256.8,243.8,'109.2 earlier depth'],
      [link('view/hardware.html#JET','Jensen Tornado Classic 100'),259,245,'95.5 behind the rim. Allow another 7 forward.']])}
    <div class="split"><div><h3>Keep the two Eminence depths separate</h3>
    <p>Compare the <a href="{src['RC96']['url']}">current specification</a> with the <a href="{esc(src['RC109']['url'])}#page=1">earlier sheet</a>. Both list 5.8 mm holes and a 231.9 mm baffle opening. Confirm the hole count and angle before using the eight-hole trial. Both models use the stated depth from the trial rim.</p>
    <p>A 6 mm adapter makes the two projections 102.5 and 115.2 mm. Only 5.12 mm remains for the adapter at the lip in the <a href="../../revision-b/speaker-fit.html">stepped tray study</a>. That misses the target by 0.88 mm even with the shallower speaker.</p>
    {math(r'155-115-24.88-2(5)=5.12~\mathrm{mm}')}
    <p>Use the deeper comparison until the exact speaker is identified. The difference is 12.7 mm.</p></div>
    <div><h3>Read the compact cabinet test separately</h3>
    <p>The <a href="../../mechanical/compact/index.html#driver">383 mm cabinet comparison</a> uses envelopes around the frame, basket, fasteners, terminals and first lead bends. Each comparison covers 1,568 profile and fastener checks plus 112 terminal checks. The 8-inch case has no flags. The 10-inch Jensen case has 27 profile or fastener flags and four terminal flags. The model checks used the original conservative profiles for both speakers.</p>
    <p>The <a href="{esc(d['jensen']['source'])}">Jensen drawing</a> gives a 95.5 mm projection behind the flange. The profile check allows 97 mm. The visible eight 8.4 × 6.5 mm slots are on a 245 mm circle. The full 102.5 mm model includes a 4.5 mm flange and 2.5 mm gasket.</p>
    <p>Check the cone, terminals, seals, support, frame angle and actual depth. The illustrative basket windows and motor shapes do not establish clearance. See <a href="evidence/outlines.json">the size comparisons</a>.</p></div></div></section>'''

def make():
    q=read('clip_fit');dims=read('outlines')
    compact=BASE.parents[1]/'mechanical/compact'
    for path in [E/'chassis.json',BASE/'drawings/receipts.json',compact/'layout.json',compact/'evidence/fit.json']:
        assert dims['inputs'][path.name]==sha256(path.read_bytes()).hexdigest()
    c=read('chassis')['parts']
    assert q['clip']==c['CLIP']['sha256']and q['tube']==c['V56']['sha256']
    assert q['layout']==dims['inputs']['layout.json'] and q['fit']==dims['inputs']['fit.json']
    src=read('receipts',BASE/'drawings')
    return retainer(q,src)+switches(dims['power'],src)+drivers(dims['drivers'],src)
