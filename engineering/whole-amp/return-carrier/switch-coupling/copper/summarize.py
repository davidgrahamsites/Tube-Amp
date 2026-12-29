"""Make the six repair details from the pre-repair and normalized outlines."""
from pathlib import Path
from html import escape
import shapely, json
from shapely import box
from hertzon.pcbimport.gerber import polygons_of
import hertzon
from importlib.metadata import version
import platform

base=Path('generated')
specs=sorted(base.glob('*-In?.json'),key=lambda p:(not p.name.startswith('T05'),p.name))
assert len(specs)==6
items=[]
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="950" viewBox="0 0 1160 950" font-family="Arial, sans-serif" fill="#edf5fa">',
     '<title>Hertzon copper boundary repairs on six inner layers</title>',
     '<desc>Each panel centers the largest patch of changed copper on one island. Orange marks added copper. Cyan outlines the copper just before the repair.</desc>',
     '<rect width="1160" height="950" fill="#000000"/>']
def label(x,y,s,size=16,fill='#edf5fa',weight=400):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}">{escape(s)}</text>')
def path_for(poly,x,y):
    def ring(r):
        return 'M'+' L'.join(f'{(X-x)*1e7:.3f},{(y-Y)*1e7:.3f}' for X,Y in r.coords)+'Z'
    return ' '.join(ring(r) for r in [poly.exterior,*poly.interiors])
def area(g,clip,x,y,fill,stroke="none"):
    for p in polygons_of(g.intersection(clip)):
        if p.area<1e-17: continue
        svg.append(f'<path fill-rule="evenodd" fill="{fill}" stroke="{stroke}" stroke-width="1.4" d="{path_for(p,x,y)}"/>')
label(30,43,'Copper changes in the Hertzon model',31,weight=700)
label(30,77,'Each view shows the largest local repair. The area beside each view covers all repairs on that island.',17,'#b8d0e3')
for j,(c,name) in enumerate([('#247297','Original copper'),('#ff9c3e','Added copper'),('#ed5d8e','Removed copper'),('#78edff','Original edge')]):
    xx=30+j*230
    svg.append(f'<rect x="{xx}" y="100" width="22" height="12" fill="{c}"/>')
    label(xx+31,112,name)
svg.append('<path d="M1012 99v12h100v-12" fill="none" stroke="#fff" stroke-width="2"/>')
label(1039,100,'10 µm',14)
for j,f in enumerate(specs):
    key=f.stem
    item=json.loads(f.read_text())
    for tail in ['plot','arc']:
        item.update(json.loads((base/f'{key}-{tail}.json').read_text()))
    item.pop('min_neighbor_before_normalization_um',None)
    item.pop('gerber_reader_1nm_xor_mm2',None)
    assert item['pieces'][0]==item['pieces'][1]==item['gerber_islands']
    assert set(item['holes']+[item['gerber_holes'],item['holes_sampled_arc']])=={item['holes'][0]}
    assert item['changed_centers']==item['contact_change_sampled_arc']==item['pinch_count_after']==0
    assert item['arc_min_neighbor_um']>0 and item['min_other_island_um']>0 and item['valid_sampled_arc'] and all(item['valid'])
    assert not item['gerber_messages']
    items.append(item)
    pp,q=[shapely.from_wkb((base/(key+'-'+s+'.wkb')).read_bytes()) for s in ['prep','fixed']]
    delta=pp.symmetric_difference(q)
    c=max(polygons_of(delta),key=lambda p:p.area).centroid
    x,y=c.x,c.y
    clip=box(x-13.5e-6,y-8.3e-6,x+13.5e-6,y+8.3e-6)
    bx,by=30+558*(j%2),145+247*(j//2)
    svg.append(f'<g transform="translate({bx} {by})">')
    svg.append('<path d="M0 0H540" stroke="#385367"/>')
    title='T05-K' if key.startswith('T05') else 'B1 Power and Control'
    label(0,30,f"{title}   /   In{item['layer']}.Cu   /   {item['nets'][0]}",21,weight=700)
    svg.append('<g transform="translate(135 138)"><rect x="-136" y="-84" width="272" height="168" fill="#000"/>')
    area(pp,clip,x,y,'#247297')
    area(q.difference(pp),clip,x,y,'#ff9c3e')
    area(pp.difference(q),clip,x,y,'#ed5d8e')
    area(pp,clip,x,y,'none','#78edff')
    svg.append('<rect x="-135" y="-83" width="270" height="166" fill="none" stroke="#354457" stroke-width="3"/></g>')
    label(291,77,f"{item['repair_xor_um2']:.3f} µm²",23,'#ffc47a',700)
    label(291,103,'Total area changed',15,'#b8d0e3')
    label(291,135,f"Island {item['island']}   •   {item['holes'][0]} holes",16)
    label(291,167,'KiCad center in mm',15,'#b8d0e3')
    xx,yy=item['max_spot_kicad_mm']
    label(291,191,f'X {xx:.6f}',16)
    label(291,214,f'Y {yy:.6f}',16)
    svg.append('</g>')
label(30,910,'The cyan outline follows the simplified copper before ring repair. All panels use the same scale.',16,'#b8d0e3')
label(30,935,'The repair kept the same holes and plated hole contacts. The KiCad boards stayed unchanged.',16,'#b8d0e3')
svg.append('</svg>')
(base/'boundary-detail.svg').write_text('\n'.join(svg)+'\n')
data=dict(scope='Six Hertzon touching-ring repairs. Planar geometry only. No mesh, field result, safety or fabrication approval.',
    versions=dict(hertzon=hertzon.__version__,KiCad=(base/'kicad-version.txt').read_text().strip(),prism=version('kicad-prism-geometry'),shapely=shapely.__version__,python=platform.python_version()),
    inputs=['engineering/whole-amp/revision-b-layout/mated-review/power/PowerControl_B.kicad_pcb','engineering/whole-amp/return-carrier/revision-k/board/T05_Return.kicad_pcb'],
    method=['Plot the designated layers in KiCad 10.0.6 without refilling. Read the Gerber with Hertzon. Select the island containing the native island interior test point.',
    'Read native KiCad copper with Hertzon using true arcs. Compare each input polygon with the plotted island. Compare the polygon after 0.05 µm simplification with its normalized form to isolate the ring repair. The pinch tolerance is 1 µm.',
    'Count holes, islands and plated drill centers that intersect the six islands. Check distance to the nearest other copper island. Repeat the contact and separation tests with the reconstructed curves sampled by Hertzon at steps of 3 degrees or less.',
    'XOR area counts copper on just one side of a comparison. Parts per million use the first area as the denominator. Compare sampled arcs separately from the ring repair. The importers use straight chords before the curve fit. The two read paths share Hertzon geometry operations.'],
    totals=dict(islands_reviewed=len(items),plated_layer_contacts=sum(x['plated_centers'] for x in items),changed_center_memberships=0,
    detected_pinches_before=sum(x['pinch_count_before'] for x in items),detected_pinches_after=0,
    max_gerber_vs_raw_xor_mm2=max(x['gerber_reader_xor_mm2'] for x in items),
    max_gerber_vs_normalized_xor_ppm=max(x['gerber_normalized_xor_ppm'] for x in items),
    min_sampled_arc_neighbor_um=min(x['arc_min_neighbor_um'] for x in items)),results=items)
(base/'boundary-check.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
print(data['versions'],data['totals'])
