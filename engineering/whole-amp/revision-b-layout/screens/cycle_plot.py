"""Place one synchronized power cycle in the report as an offline SVG plot."""
from pathlib import Path
import argparse
import json

HERE=Path(__file__).resolve().parent


def plot(c):
    assert c['step_us']==4 and c['start_s']==.815 and c['end_s']==.816
    svg=['<svg viewBox="0 0 680 462" role="img" aria-labelledby="plotname plotdesc" '
         'xmlns="http://www.w3.org/2000/svg">',
         '<title id="plotname">EL34 screen and plate power during one cycle</title>',
         '<desc id="plotdesc">The V5 pulses precede V6 by about half a cycle. '
         'Both screens cross 8 W. V5 plate power briefly crosses 25 W.</desc>']
    def label(x,y,t,extra=''):
        svg.append(f'<text x="{x}" y="{y}" {extra}>{t}</text>')
    def line(x1,y1,x2,y2,attr):
        svg.append(f'<path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}" {attr}/>')
    svg.append('<rect width="680" height="462" fill="#f5f8fb"/>')
    for base,name,title,cap,level in [(198,'screen_W','Screen power',20,8),(400,'plate_W','Plate power',40,25)]:
        label(67,base-166,title,'font-weight="700"')
        for val in (0,level,cap):
            y=base-145*val/cap
            color='#566474' if val==level else '#becbd5'
            attr=' stroke-dasharray="6 5"' if val==level else ''
            line(67,y,642,y,'stroke="'+color+'"'+attr)
            label(56,y+5,str(val),'text-anchor="end"')
        label(20,base-65,'W','text-anchor="middle"')
        for step in range(5):
            x=67+575*step/4
            line(x,base-145,x,base,'stroke="#d6e0e6"')
            if name=='plate_W':
                label(x,base+26,f'{step/4:g}','text-anchor="middle"')
        for side,color in (('V5','#225786'),('V6','#ab4721')):
            vals=c[side][name]
            assert len(vals)==251 and min(vals)>=0 and max(vals)<=cap
            points=' '.join(f'{67+i*575/250:.2f},{base-145*q/cap:.2f}' for i,q in enumerate(vals))
            svg.append(f'<polyline points="{points}" fill="none" stroke="{color}" '
                       'stroke-width="3.2" stroke-linejoin="round"/>')
    for x,side,color in ((440,'V5','#225786'),(544,'V6','#ab4721')):
        line(x,25,x+31,25,f'stroke="{color}" stroke-width="4"')
        label(x+38,31,side,'font-weight="700"')
    label(355,452,'Time from 815 ms, in milliseconds','text-anchor="middle"')
    return '\n'.join(svg+['</svg>'])


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--verify',action='store_true')
    args=ap.parse_args()
    c=json.loads((HERE/'evidence/terminals.json').read_text())['drive-220-128']['display']
    page=HERE/'drive.html'
    source=page.read_text()
    start,end='<!-- begin-cycle -->','<!-- end-cycle -->'
    before,rest=source.split(start)
    _,after=rest.split(end)
    updated=before+start+'\n'+plot(c)+'\n'+end+after
    if args.verify:
        if updated!=source:
            raise SystemExit('Stale trace plot')
    else:
        page.write_text(updated)
    print('Checked four traces of one captured cycle')


if __name__=='__main__':
    main()
