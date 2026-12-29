"""Render the 36 ms, light-load upper margin from the sealed transient records."""
from pathlib import Path
import json,sys
D=Path(__file__).resolve().parent/'evidence'
RUNS=[('moved','#6a5f83','6.80 kΩ · 780 pF'),('limited','#005eab','6.19 kΩ · 780 pF'),
      ('prior','#147777','5.76 kΩ · 780 pF'),('joint','#b33720','5.76 kΩ · 779.4 pF')]
def render():
    data=json.loads((D/'summary.json').read_text())['sustained']
    high=json.loads((D/'avg-joint.json').read_text())['rows'][0]['limits'][1]
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1020 432" role="img">',
         '<title>Margin below the upper limit at 20 kHz, averaged bridge</title>',
         '<rect width="1020" height="432" rx="10" fill="#f6f9fc"/>',
         '<g font-family="Arial,sans-serif" font-size="18" fill="#203b53">',
         '<text x="30" y="35" font-size="21" font-weight="700">Room below the upper limit (mV)</text>']
    X=lambda t:80+683*t/36
    Y=lambda m:325-m*.55
    out.append('<rect x="80" y="325" width="683" height="55" fill="#ffe8e0"/>')
    for y in range(-100,501,100):
        col='#7e8b97' if y==0 else '#c8d4e1'
        out.append(f'<path d="M80,{Y(y)}h683" stroke="{col}"/><text x="69" y="{Y(y)+6}" text-anchor="end">{y}</text>')
    for ms in range(0,37,6):
        out.append(f'<text x="{X(ms)}" y="412" text-anchor="middle">{ms}</text>')
    out.append('<text x="804" y="412">Time (ms)</text>')
    for tag,color,label in RUNS:
        doc=json.loads((D/f'soak-{tag}-lighter-300-720.json').read_text())
        assert data[tag]['margin_V']==doc['minimum_margin_V']
        values=[(high-v)*1000 for v in doc['levels_Vpk']]
        assert min(values)>-100 and max(values)<500
        line=' '.join(f'{X(i/20):.2f},{Y(v):.2f}' for i,v in enumerate(values,14))
        style='stroke-dasharray="7 5"' if tag=='moved' else ''
        out.append(f'<polyline points="{line}" stroke="{color}" stroke-width="3.2" {style} fill="none"/>')
        out.append(f'<circle cx="763" cy="{Y(values[-1]):.2f}" r="4" fill="{color}"/>')
        dy={'limited':-3,'prior':5}.get(tag,0)
        out.append(f'<text x="778" y="{Y(values[-1])+dy+6:.2f}" fill="{color}">{label}</text>')
    return '\n'.join(out+['</g></svg>',''])
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--save'],['--check'])
    p=D/'hold.svg'
    svg=render()
    if sys.argv[-1]=='--save':p.write_text(svg)
    assert p.read_text()==svg
