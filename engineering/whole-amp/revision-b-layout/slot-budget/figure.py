"""Draw the measured In1 return plane, two cuts and selected conductors. Read-only."""
import json
import sys
from html import escape
from shapely.geometry import box
from variant import D,L,p,TRIAL


def figure():
    ref=json.loads((D/'disk.json').read_bytes())
    board=L/'slot-review'/p.NAME
    assert p.sha(board)==ref['hashes']['.kicad_pcb']
    panel=p.load_board(board)
    parts=list(p.features(panel))
    bores={q.id:q.drill for q in panel.pads()}
    clip=box(0,64.5,54.8,81)
    plane,=[q.core.intersection(clip) for q in parts if q.kind=='fill'and q.layers==('In1.Cu',)]
    ink='#0e202f'
    to=['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="330" viewBox="-1 64.5 56 16.5" role="img" aria-labelledby="title desc">',
        '<title id="title">H4 and the two milled slots</title>',
        '<desc id="desc">An orange ring shows the assumed mount over the left bore. Slate shows the first buried ground fill. Two horizontal white slots leave space for the pink HREF track on the fifth internal layer.</desc>',
        f'<rect x="-1" y="64.5" width="56" height="16.5" fill="{ink}"/>']
    add=to.append
    colors={'EARLY_A':'#64dffe','EARLY_B':'#64dffe','B_EARLY':'#64dffe','HREF':'#fd91db',
         'GND':'#a1bdd1','HTR_UP_1':'#cab9fa','HTR_LOW_1':'#cab9fa'}
    def path(pts,color,width,style=''):
        d='M'+'L'.join(f'{x:g},{y:g}'for x,y in pts)
        add(f'<path d="{d}" stroke="{color}" stroke-linejoin="round" stroke-linecap="round" stroke-width="{width:g}" fill="none" {style}/>')
    def circle(x,y,r,fill,outline='none',w=.06):
        add(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{fill}" stroke="{outline}" stroke-width="{w:g}"/>')
    def label(x,y,text,color='#fff',size=.86):
        add(f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" text-anchor="middle" font-weight="bold" font-family="Arial,sans-serif" fill="{color}" paint-order="stroke" stroke="{ink}" stroke-width=".18">{escape(text)}</text>')
    for poly in getattr(plane,'geoms',[plane]):
        data=''.join('M'+'L'.join(f'{x:.4f},{y:.4f}'for x,y in r.coords)+'Z'
                      for r in (poly.exterior,*poly.interiors))
        add(f'<path d="{data}" fill="#3e5974" fill-rule="evenodd"/>')
    path([(0,64.5),(0,81)],'#adc9df',.08)
    for s in parts:
        if s.kind!='track' or s.net not in colors or not clip.intersects(s.core):continue
        path(s.core.coords,colors[s.net],2*s.radius)
    for s in parts:
        if s.kind!='pad' or s.net not in colors or not clip.intersects(s.core):continue
        x,y=s.key[2:4]
        assert s.radius>0
        circle(x,y,s.radius,colors[s.net])
        circle(x,y,bores[s.where]/2,ink)
    h=ref['checked']['mounts']['H4']
    circle(h['x'],h['y'],3.45,'none','#ffbf76',.14)
    circle(h['x'],h['y'],1.6,ink,'#ffbf76')
    for a,b in TRIAL.slot_x:path([(a,TRIAL.y),(b,TRIAL.y)],'#f3f6ff',TRIAL.width)
    path([(3.7,71.9),(16.24,70.1)],'#ffc887',.10,'stroke-dasharray=".26 .22"')
    path([(30.14,70.1),(34.55,72.95),(32.92,77.40)],'#ffc887',.14,'stroke-dasharray=".25 .17"')
    circle(34.55,72.95,.2,'#be4e18')
    label(3.70,72.2,'H4','#ffce89')
    label(3.9,67.3,'Ø6.90 envelope','#ffce89')
    label(10.45,70.12,'8.319 mm','#ffd79e')
    label(17.3,68.1,'R552.2')
    label(22.7,66.15,'GND fill · In1','#d7e9ff')
    label(30.14,68.1,'R551.2')
    label(45.38,68.1,'R551.1')
    label(36.7,66.15,'HREF · In5','#ffb5e2')
    label(31.25,75.9,'R521.2')
    label(39.4,77.1,'≥8.2899 mm','#ffd79e')
    path([(34.7,74.0),(37.5,76.1)],'#ffc887',.06)
    label(18.2,73.22,'Slot 1 · 1.30 mm','#f8fcff',.80)
    label(46.60,73.22,'Slot 2 · 1.30 mm','#f8fcff',.80)
    label(10.2,79.7,'R523 · heater divider')
    label(37.2,79.7,'R521 · heater divider')
    add('</svg>')
    return '\n'.join(to)+'\n'


if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--write'])
    svg=figure()
    path=D/'slots.svg'
    if sys.argv[1:]==['--write']:path.write_text(svg)
    assert path.read_text()==svg
    print('figure.py',len(svg),'characters')
