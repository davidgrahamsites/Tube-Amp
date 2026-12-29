"""Publish the B1 use lookup and the remaining physical scope without double counting."""
import collections,csv,hashlib
from base import *
from catalog import read
from open_groups import groups
def source(index):
    cab=BASE.parents[1]/'mechanical/compact/evidence'
    summary=read('use_check')
    for file in [E/(k+'.js')for k in ('main','power','reverb','panel')]+[E/'chassis.json',cab/'uses.json',BASE.parent/'build-review/evidence/uses.csv']:
        assert hashlib.sha256(file.read_bytes()).hexdigest()==summary['input_sha'][file.name],file
    with (E/'use_links.csv').open(newline='')as f:raw=list(csv.DictReader(f))
    assert len(raw)==summary['rows']==573
    assert collections.Counter(r['reason']for r in raw)==summary['counts']
    assert len(set(r['model']for r in raw))==summary['distinct_views']==492
    assert len(summary['changes'])==12
    for n,d in enumerate(raw,1):
        assert n==int(d['number'])
        assert d['model']in index and index[d['model']]['view']==d['review'],(d['model'],d['review'])
        assert d['detail']=='packages.html#'+d['model']
        if d['earlier_view']:
            name=d['earlier_view'].split('#')[-1]
            assert index['loose-'+name]['view']==d['earlier_view']
            assert n in summary['changes']
        else:assert n not in summary['changes']
    assert summary['additional_prior_views']==3
    return raw,summary
def entries(rows):
    lines=[[v['number'],esc(v['ref']),(link(v['earlier_view'],v['mpn']+' ↗')if v['earlier_view']else esc(v['mpn'])),link(v['review'],v['study_name']+' ↗'),link(v['detail'],'Details')]for v in rows]
    header=['Original B1 view','P1 or cabinet trial'] if rows[0]['earlier_view'] else ['B1 record','Modeled part']
    return table(['Row','Part ID',*header,'Evidence'],lines,'useTable')
def remaining(index):
    items=groups();rows=[]
    for key,ids,note in items:
        links=[]
        for k in ids.split():
            name='loose-'+k if '-'not in k else k
            section=index[name]
            links.append(link(section['view'],section['ref']+' ↗'))
        rows.append([esc(key),' · '.join(links) if links else 'Open',esc(note)])
    return table(['Equipment group','Related 3D view','What to confirm'],rows,'groupTable')
def make(data):
    index={v['id']:v for v in data['rows']}
    rows,q=source(index)
    changes=[v for v in rows if int(v['number'])in q['changes']]
    assert len(changes)==12
    buckets=collections.defaultdict(list)
    for row in rows:buckets[row['reason']].append(row)
    audit=''.join(f'<details class="card"><summary>{esc(k)} &nbsp; · &nbsp; {len(v)}</summary>{entries(v)}</details>'for k,v in buckets.items() if not k.endswith('change'))
    title=heading('Parts list · electric B1','Match the part to the model','Use the board name and part ID together. Open a model to turn it. Select Details to check the drawing and its limits.')
    body=title+f'''<div class="stripe"><div><strong>573</strong><span>Original list entries</span></div><div><strong>492</strong><span>Current linked views</span></div>
      <div><strong>12</strong><span>Proposed replacements</span></div><div><strong>35</strong><span>Open equipment groups</span></div></div>
      <nav class="tabs"><a href="#changed">Proposed replacements</a><a href="#records">Other entries</a><a href="#open">Open equipment</a><a href="evidence/use_links.csv">Download CSV ↗</a></nav>
      <section class="split"><div><h2>Read each count once</h2>
      <p>The B1 list contains 433 board positions, 57 plugs and 29 crimp contact entries. The other 54 entries cover controls, shared socket models and external parts. A single entry can cover several pieces. A model can appear on several rows.</p>
      <p>The {len(index)}-record <a href="packages.html">part finder</a> also shows alternate layouts, T05, mounting holes, test points and loose studies. The 35 open groups below still require work. The counts do not set purchase quantities.</p></div>
      <div class="card"><h3>Start with the part that is hardest to measure</h3>
      <p>The <a href="view/hardware.html#CLIP">EL34 retainer</a> uses an estimated shape. The 40 mm trial spacing comes from the socket. The <a href="view/hardware.html#MATR0206">Mable transformer</a> has a separate space reservation. Neither supplies a drill pattern.</p>
      <p>R605 stays external. Follow the <a href="view/index.html#reverb/R605">Reverb landing</a> to the <a href="view/hardware.html#R605">resistor body</a>. Count that resistor once.</p></div></section>
      <section id="changed"><div class="eyebrow">01 &nbsp; / &nbsp; Proposals</div><h2>Check the 12 changes</h2>
      <p>Ten panel controls change from solder lugs to board terminals. J902 uses the side-entry header in place of the top-entry part. The cabinet study uses the larger 75 W supply. Confirm availability in China, dimensions and electrical operation before adopting any change.</p>
      <p>Select either part number below. Three earlier models cover all 12 original positions. The 492 linked views above count the trial versions. The earlier models add three comparison views.</p>
      <div class="split"><div class="card"><h3>Check the knob and shaft</h3>
      <p>The earlier <a href="view/hardware.html#RV10">Alpha RV24AF-10</a> has solder lugs and a smooth 6.35 mm shaft. Its <a href="https://cdnimages.opentip.com/Docs/CED/r-va1ma_specification_sheet.pdf#page=1">R1 drawing</a> gives 6.25 to 6.35 mm. The <a href="view/hardware.html#KNOB">knob model</a> assumes a 6.40 mm bore. That leaves only 0.05 to 0.15 mm across the diameter. Check the actual bore, depth, locating tab and set screw.</p>
      <p>The <a href="https://www.taiwanalpha.com/downloads?id=104&amp;target=products#page=3">P1 family drawing</a> shows a 6 mm knurled shaft. The trial uses three board leads. Verify the order code before adopting it. Power trimmer RV10 is a different part.</p></div>
      <div class="card"><h3>Check the mounting row</h3>
      <p>View both cases from the base. The lengths match. Case 239A is 82 mm wide. Case 240A is 97 mm wide. From the long wall shown in the drawing, the bottom row moves from 40.5 to 45.5 mm. Both patterns have 55 mm between centers. Only the illustrated wall shows the 74 mm side pair. These drawings give different bottom M3 length callouts. Do not reuse the hole locations or screw choice.</p>
      <p>Check <a href="view/hardware.html#B3B">top entry</a> against <a href="view/index.html#panel/J902">side entry</a> at J902. Both have 2 mm pitch. The wire exits change direction. See the <a href="fit.html#seating">plug stop</a>.</p></div></div>
      {entries(changes)}</section>
      <section id="records"><div class="eyebrow">02 &nbsp; / &nbsp; Linked entries</div><h2>Inspect the other 561 entries</h2>
      <p>Open a group. The row number follows the original <a href="../build-review/evidence/uses.csv">B1 list</a>. Check the evidence grade for each part. One-to-one links do not confirm that a model matches every production tolerance.</p>
      {audit}</section>
      <section id="open"><div class="eyebrow">03 &nbsp; / &nbsp; Open work</div><h2>Keep 35 equipment groups open</h2>
      <p>These groups come from the <a href="../../mechanical/compact/evidence/fit.json">cabinet record</a>. A related view shows only the named item. For example, a contactor body does not include a proven drive circuit. See the <a href="fit.html">fit checks</a> for the geometric limits.</p>
      {remaining(index)}</section>'''
    return system('coverage','Parts coverage',body,{'B1':'The three original electric boards and their external parts.',
      'Use':'One line in the parts list. A line may require more than one item.',
      'Crimp contact':'The metal contact attached to one wire inside a plug.',
      'Solder lug':'A metal tab for a soldered wire. A board terminal mounts directly to a board.',
      'Landing':'A place for connecting an external part to a board.',
      'Trial':'A comparison that can be rejected or revised. It has no purchase or fabrication approval.'})
