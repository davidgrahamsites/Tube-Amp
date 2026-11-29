"""Draw the actual CB-151 comparison boxes for an on-screen underside review."""
from html import escape
import json
from pathlib import Path

REVIEW = Path(__file__).resolve().parents[1] / 'review'


def diagram(data):
    width, depth = data['tray_xy_mm']
    # The displayed area starts at x=115 mm. It includes the complete proposed transformer.
    sx = lambda x: 34 + 2.7*(x-115)
    scale = 2.7
    top = 96
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 545" role="img" aria-labelledby="title desc">',
           '<title id="title">Auxiliary reservoir bank below the power end of the tray</title>',
           '<desc id="desc">Trial underside plan. The two cans lie across the tray. Their terminal ends face the fuse holder across a partition. The transformer is to the left. No drill pattern.</desc>',
           '<style>text{font:15px system-ui, sans-serif;fill:#172d37}.head{font-size:24px;font-weight:650}.part{font-size:14px;font-weight:600}rect{stroke-width:1.4}</style>',
           '<rect width="940" height="545" fill="#fbfaf7"/>',
           '<text x="26" y="35" class="head">Reservoir bank · underside plan</text>',
           '<text x="26" y="61">Front at the top. Power end at the right. Millimetres. Geometry for review.</text>']
    boxes = data['transverse_terminals_toward_holder']['bounds_xyzxyz_mm']
    def rect(x,y,w,h,fill,line):
        svg.append(f'<rect x="{sx(x):.2f}" y="{top+scale*y:.2f}" width="{scale*w:.2f}" height="{scale*h:.2f}" fill="{fill}" stroke="{line}"/>')
    rect(115,0,width-115,depth,'#e8edf0','#293e47')
    left, right = data['pocket_x_mm']
    rect(left,depth-data['rear_step_mm'],right-left,data['rear_step_mm'],'#fbfaf7','#293e47')
    colors = {'transformer':('#d1d4dc','#586272'),'fuse holder':('#e3b875','#86541d'),
              'DIN rail':('#c6c1b9','#746a59'),'vent partition':('#7a544c','#53382f'),
              'mount':('#b6c2d4','#667a90'),'zone':('#f9e8cb','#b88c51'),'can':('#a3cdba','#35755b')}
    for n in ['DIN rail','transformer','fuse holder','positive can mount','negative can mount',
              'positive can terminal space','negative can terminal space','positive can','negative can','vent partition']:
        b=boxes[n]
        k = n if n in colors else ('mount' if 'mount' in n else 'zone' if 'terminal' in n else 'can')
        rect(b[0],b[1],b[3]-b[0],b[4]-b[1],*colors[k])
    for x,y,label in [(125,55,'Aux transformer'),(222,53,'Four fuses'),(335,37,'Positive can'),(335,97,'Negative can'),
                       (322,-3,'Terminals ←'),(400,-3,'Studs →')]:
        svg.append(f'<text x="{sx(x):.1f}" y="{top+scale*y:.1f}" class="part">{escape(label)}</text>')
    svg += ['<text x="26" y="480">Tan bands reserve 25 mm at the terminal decks. Blue ends reserve 26 mm for insulated mounting hardware.</text>',
            '<text x="26" y="508">Fixed depth 67.2 mm before the outer guard and wiring. Cabinet fit and fuse-door travel remain open.</text></svg>']
    return '\n'.join(svg)+'\n'


if __name__ == '__main__':
    data=json.loads((REVIEW/'reservoir-stud-bank.json').read_text())
    (REVIEW/'reservoir-stud-bank.svg').write_text(diagram(data))
