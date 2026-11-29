"""Draw the two horizontal boards and the upright board face from saved PCB coordinates."""
from html import escape
from pathlib import Path
import json
import pcbnew as k

MODULE=Path(__file__).resolve().parents[1]
plan=json.loads((MODULE/'chassis.json').read_text())
dimensions=json.loads((MODULE/'review/placement-checks.json').read_text())['boards']
svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 584" role="img"><title>Three-board placement in the proposed tray</title><style>text{font-family:Arial,sans-serif;fill:#183331} .label{font-size:15px;font-weight:bold}.note{font-size:13px}.micro{font-size:2.3px;text-anchor:middle}</style><rect width="980" height="584" fill="#faf8f1"/>']


def text(x,y,message,kind='note'):
    svg.append(f'<text x="{x}" y="{y}" class="{kind}">{escape(message)}</text>')


def rect(x,y,w,h,fill,stroke='none',sw=.4):
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def draw_board(name,x,y,w,h,fill):
    svg.append(f'<g transform="translate({x} {y})">')
    if name=='Main':
        vertices=' '.join(f'{x},{y}' for x,y in plan['main_outline_xy'])
        svg.append(f'<polygon points="{vertices}" fill="{fill}" stroke="#31504c" stroke-width=".6"/>')
    else:
        rect(0,0,w,h,fill,'#31504c',.6)
    b=k.LoadBoard(str(MODULE/'boards'/('Renegade_'+name+'.kicad_pcb')))
    for f in b.GetFootprints():
        ref=f.GetReference()
        box=f.GetBoundingBox(False,False)
        a,c,bw,bh=[v/1e6 for v in (box.GetX(),box.GetY(),box.GetWidth(),box.GetHeight())]
        color='#fff1c7' if ref in ('C12','C13','C25','C26','C801','C802','C803','C804') else '#d2e5dc'
        face='back' if f.IsFlipped() else 'front'
        if f.IsFlipped():
            color='#e5cee6'
        svg.append('<g><title>'+escape(f'{ref}  {f.GetValue()} ({face})')+'</title>')
        rect(a,c,bw,bh,color,'#496d65',.22)
        if bw>=8 and bh>=4:
            text(a+bw/2,c+bh/2+.7,ref,'micro')
        svg.append('</g>')
    svg.append('</g>')


text(36,36,'Tray plan  •  front wall at top','label')
text(36,57,'Light violet marks parts on the back of a board. Hover over a body for its reference, value and face.')
svg.append('<g transform="translate(38 75) scale(2.05)">')
svg.append('<path d="M0 0H440V130H280.7V115H159.3V130H0Z" fill="#e8e5d9" stroke="#384f4a" stroke-width="1"/>')
draw_board('Main',*plan['horizontal_board_origins']['Main'],*dimensions['Main']['size_mm'],'#8cbaaa')
draw_board('PowerControl',*plan['horizontal_board_origins']['PowerControl'],*dimensions['PowerControl']['size_mm'],'#93aebf')
rev=plan['reverb']
rect(rev['face_x']-rev['board_thickness'],rev['front_y'],rev['board_thickness'],dimensions['Reverb']['size_mm'][0],'#775e93')
rect(*plan['sink_xywh']['SK426'],'#c69c6a','#805e45')
rect(*plan['sink_xywh']['SK624'],'#c69c6a','#805e45')
svg.append('</g>')
text(86,371,'Main audio  ·  158 × 121 mm stepped','label')
text(435,371,'Power and Control  ·  248 × 93 mm','label')
text(36,408,'Upright Reverb board  ·  100 × 72 mm','label')
svg.append('<g transform="translate(42 423) scale(2)">')
draw_board('Reverb',0,0,100,72,'#aa9cbb')
svg.append('</g>')
text(266,451,'The purple line at the left end of the tray shows this board edge-on.')
text(266,477,'JR4 exits toward the rear. The brown rectangles are the two regulator sinks.')
text(266,503,'The recessed PA heatsink mounts outside the stepped rear wall.')
text(266,529,'Tube sockets, magnetics, harnesses, brackets and the speaker still need a 3D fit check.')
text(266,555,'Dimensions in millimetres. Board placement only. Use the Fischer PDF for the paper gauge.')
svg.append('</svg>')
(MODULE/'review/placement.svg').write_text('\n'.join(svg)+'\n')
