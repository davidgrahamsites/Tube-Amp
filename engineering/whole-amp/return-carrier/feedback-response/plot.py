"""Draw the retained 10 ns data without smoothing or reconstruction."""
import argparse
import json
from pathlib import Path

E=Path(__file__).resolve().parent/'evidence'
OUT=E/'response.svg'


def plot():
    data=json.loads((E/'crosscheck.json').read_text())
    body=['<svg xmlns="http://www.w3.org/2000/svg" width="980" height="388" viewBox="0 0 980 388">',
        '<title>U1B response to a positive 10 mV step</title>',
        '<desc>H rises to about 21 mV on either stimulus. K stays below 11.5 mV at this load.</desc>',
        '<rect width="980" height="388" fill="#0b1522"/>',
        '<g font-family="Arial, sans-serif" font-size="17" fill="#f3f6fa">',
        '<text x="24" y="34" font-weight="bold">EQMID change (mV)</text>']
    for i,(tag,color) in enumerate([('T05-H','#f89d77'),('T05-K','#61d7ed'),('10 mV target','#d1d6e1')]):
        x=446+i*160
        style='stroke-dasharray="5 4"' if i==2 else ''
        body.extend([f'<path d="M{x} 27h30" stroke="{color}" stroke-width="3" {style}/>',
                     f'<text x="{x+40}" y="33">{tag}</text>'])
    for idx,(signal,label) in enumerate([('B','Input offset'),('bias','Bias feed through R17')]):
        x=58+idx*481
        body.append(f'<text x="{x}" y="73" font-weight="bold">{label}</text>')
        for j in range(7):
            a=x+68*j
            body.extend([f'<path d="M{a} 94V314" stroke="#2e4156"/>',
                         f'<text x="{a}" y="339" text-anchor="middle">{j}</text>'])
        for j in [0,5,10,15,20]:
            y=314-10*j
            style='stroke="#d1d6e1" stroke-dasharray="5 4"' if j==10 else 'stroke="#3b4e63"'
            body.extend([f'<path d="M{x} {y}h408" {style}/>',
                         f'<text x="{x-10}" y="{y+6}" text-anchor="end">{j}</text>'])
        for tag,color in [('H','#f89d77'),('K','#61d7ed')]:
            trace=data['traces'][tag][signal]['trace_mV']
            assert len(trace)==601 and max(trace)<22 and min(trace)>-.01
            pts=' '.join(f"{x+n*data['step_us']*68:.2f},{314-10*v:.2f}" for n,v in enumerate(trace))
            body.append(f'<polyline points="{pts}" stroke="{color}" stroke-width="2.6" fill="none"/>')
    body.extend(['<text x="490" y="373" text-anchor="middle">Time from the start of the step (µs)</text>','</g></svg>'])
    return '\n'.join(body)+'\n'


if __name__=='__main__':
    assert __debug__
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--save',action='store_true')
    mode.add_argument('--check',action='store_true')
    if parser.parse_args().save:
        OUT.write_text(plot())
    else:
        assert OUT.read_text()==plot()
    print('plot.py · four traces, 601 samples each')
