"""Draw the four measured model time histories on a shared linear margin scale."""
from pathlib import Path
import json,sys
E=Path(__file__).resolve().parent.parent/'evidence'
out=E/'held-level.svg'
src=[('choke-1','Original low','#4969a5'),('choke-2','Original high','#af3625'),
     ('cross-3','Matched low','#03695f'),('cross-4','Matched high','#995408')]


def level(row):return 426-0.57*row

def x(cycle):return 74+(cycle-18)*594/702


def draw():
    a=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 510" font-family="system-ui,sans-serif" font-size="18" fill="#102940">',
        '<title>20 kHz signed voltage margin through 36 ms</title>',
        '<desc>The original high case crosses below zero. The matched high case retains 74.6 mV. Both lower margins rise.</desc>',
        '<rect width="900" height="510" fill="#f3f8fd" rx="9"/>',
        '<text x="18" y="32" font-weight="700">Margin, mV</text><text x="460" y="502" text-anchor="end">Elapsed time, ms</text>',
        '<rect x="74" y="426" width="594" height="29" fill="#fde6e1"/>']
    for j in range(0,601,100):
        y=level(j)
        a.extend([f'<path d="M74 {y}H668" stroke="'+('#932d29'if j==0 else '#d0dae7')+'"/>',
                  f'<text x="59" y="{y+6}" text-anchor="end">{j}</text>'])
    for j in (18,180,360,540,720):
        a.extend([f'<path d="M{x(j)} 75V456" stroke="#d5e0eb"/>',
                  f'<text x="{x(j)}" y="477" text-anchor="middle">{j/20:g}</text>'])
    for name,label,color in src:
        doc=json.loads((E/('tone-hold-'+name+'-600-720.json')).read_text())
        assert doc['steps']==600 and not doc['release'] and not doc['hardware_verified']
        pts=doc['windows']
        assert [r['cycle']for r in pts]==list(range(18,721))
        path=' '.join(f"{x(r['cycle']):.2f},{level(1000*r['margin_V']):.2f}"for r in pts)
        y=level(1000*pts[-1]['margin_V'])
        a.extend([f'<polyline points="{path}" stroke="{color}" stroke-width="4" fill="none"/>',
            f'<circle r="5" cx="668" cy="{y}" fill="{color}"/>',
            f'<text x="684" y="{y+5}" fill="{color}" font-weight="650">{label}</text>'])
    a+=['<path d="M257.62 426v-44h-25" fill="none" stroke="#af3625"/>',
        '<text x="74" y="372" fill="#9c3220">First miss at 11.75 ms</text>','</svg>']
    return '\n'.join(a)+'\n'


if __name__=='__main__':
    if '--check'in sys.argv:assert draw()==out.read_text()
    else:out.write_text(draw())
