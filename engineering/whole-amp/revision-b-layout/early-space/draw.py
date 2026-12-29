"""Draw a local plan of the guard revision. SVG coordinates match board mm."""
from html import escape
import json
import panel as p


def svg():
    data=json.loads((p.D/'guard.json').read_bytes())
    assert data['pcb']==p.FINAL
    board=p.raw(p.GUARD)
    lines=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1 50 86 34" width="1032" height="408" role="img" aria-labelledby="title desc">',
        '<title id="title">Power board around the two discharge slots</title>',
        '<desc id="desc">R552 through R550 are between the C12 and C13 ground pads and the heater dividers. Two slots separate them. HREF passes between the slot ends. H4 is at the far left.</desc>',
        '<rect x="-1" y="50" width="86" height="34" fill="#000"/>',
        '<path d="M0 50V84" stroke="#aab4bd" stroke-width=".12"/>']
    add=lines.append
    colors={'GND':'#89a1b5','B_PRE':'#ffaf53','B_EARLY':'#5fdcff','EARLY_A':'#e8ca81',
            'EARLY_B':'#e8ca81','HREF':'#ed8eda','HTR_UP_1':'#b195ff','HTR_LOW_1':'#b195ff'}
    def label(x,y,text,fill='#f6f9ff',size=1.4):
        add(f'<text x="{x}" y="{y}" text-anchor="middle" fill="{fill}" font-family="Arial, sans-serif" font-size="{size}" font-weight="bold" paint-order="stroke" stroke="black" stroke-width=".35">{escape(text)}</text>')
    def disk(x,y,r,color,stroke='none',width=.1):
        add(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{color}" stroke="{stroke}" stroke-width="{width}"/>')
    def line(x,y,x2,y2,w,color):
        add(f'<path d="M{x:g} {y:g}L{x2:g} {y2:g}" fill="none" stroke="{color}" stroke-width="{w:g}" stroke-linecap="round"/>')
    for t in board.tracks:
        net=p.canonical(t.net)
        if net not in colors or min(t.start[0],t.end[0])>85 or max(t.start[1],t.end[1])<49:continue
        if min(t.start[1],t.end[1])>85:continue
        x,y=t.start
        line(x,y,*t.end,t.width,colors[net])
    for ref,row in data['front']['components'].items():
        if ref not in p.REFS:continue
        x,y,x1,y1=row['body']['bounds_mm']
        endpoints=[u for u in data['terminals']if u['part'].startswith(ref+'.')]
        line(endpoints[0]['x'],endpoints[0]['y'],endpoints[-1]['x'],endpoints[-1]['y'],.23,'#b9cadb')
        add(f'<rect x="{x:g}" y="{y:g}" width="{x1-x:g}" height="{y1-y:g}" fill="#152130" stroke="#7c97b4" stroke-width=".12"/>')
        if ref!='R17':label((x+x1)/2,70.57,ref)
    for pad in board.pads():
        if pad.x>85 or not 50<pad.y<84:continue
        n=p.canonical(pad.net)
        if pad.ref=='H4':
            disk(pad.x,pad.y,3.45,'none','#fc9683',.17)
            disk(pad.x,pad.y,1.6,'#27384b','#ffe5cf')
            continue
        if n not in colors:continue
        c=colors[n]
        if pad.shape=='rect':
            add(f'<rect x="{pad.x-pad.size[0]/2:g}" y="{pad.y-pad.size[1]/2:g}" width="{pad.size[0]}" height="{pad.size[1]}" fill="{c}"/>')
        else:
            assert abs(pad.size[0]-pad.size[1])<1e-6
            disk(pad.x,pad.y,pad.size[0]/2,c)
        if pad.drill:disk(pad.x,pad.y,pad.drill/2,'#000')
    for slot in data['slots']:
        x1,x2=slot['centers']
        line(x1,slot['y'],x2,slot['y'],2*slot['r'],'#f2f6fc')
    label(4,66.5,'H4 · Ø6.90','#fc9683',1.26)
    label(6.9,55,'R17.1')
    label(26.85,59.05,'C12.2 · GND')
    label(55.15,59.05,'C13.2 · GND')
    label(20,54.7,'B_EARLY · In3',colors['B_EARLY'])
    label(62.9,65.1,'B_PRE · In2',colors['B_PRE'])
    label(48.3,56,'HREF · In5',colors['HREF'])
    label(19.65,75.6,'Slot 1 · 1.30 mm')
    label(46.5,75.6,'Slot 2 · 1.30 mm')
    label(29.5,81,'R521.2')
    line(31.8,80,32.9,78.4,.10,'#fff')
    label(31.1,67,'R551.2')
    line(30.8,67.35,30.2,69.0,.10,'#fff')
    label(77,57.8,'0.68 mm',colors['B_PRE'])
    label(77,59.6,'face gap',colors['B_PRE'])
    line(74.8,57.3,69.25,55.6,.12,'#fafafa')
    disk(69.25,55.6,.9,'none','#fff',.12)
    add('</svg>')
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    import sys
    path=p.D/'guard.svg'
    text=svg()
    if sys.argv[1:]==['--write']:path.write_text(text)
    assert path.read_text()==text
    print('draw.py',len(text),'SVG bytes')
