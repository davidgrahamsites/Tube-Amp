"""Draw the loaded 780 pF example from the retained comparison grid."""
from pathlib import Path
import json
import sys
E=Path(__file__).resolve().parent/'evidence'


def graph():
    report=json.loads((E/'limit.json').read_bytes())
    assert report['trial_pF']==[1198,780]
    w=['<svg xmlns="http://www.w3.org/2000/svg" width="920" height="372" viewBox="0 0 920 372">',
       '<title>JR1 gain change with the 780 pF trial</title>',
       '<desc>All three traces stay within the half-decibel comparison. The lower endpoint dips near 16 kHz.</desc>',
       '<rect width="920" height="372" fill="#101d2d"/>',
       '<g font-family="Arial, sans-serif" font-size="17" fill="#edf5ff">',
       '<text x="22" y="32" font-weight="bold">JR1 gain change (dB)</text>',
       '<rect x="74" y="70" width="204" height="236" fill="#16364a"/>']
    X=lambda f:74+815*f/20000
    Y=lambda d:188-236*d
    for d in (-.5,-.25,0,.25,.5):
        y=Y(d)
        color='#ecbd7a' if abs(d)==.5 else '#49637d'
        w.append(f'<path d="M74 {y}H889" stroke="{color}" stroke-dasharray="6 4"/>')
        w.append(f'<text x="63" y="{y+6}" text-anchor="end">{d:+.2f}</text>')
    for n in (0,5,10,15,20):
        x=X(n*1000)
        w.append(f'<path d="M{x} 70V306" stroke="#48637e" />')
        w.append(f'<text x="{x}" y="332" text-anchor="middle">{n}</text>')
    w.append('<text x="476" y="360" text-anchor="middle">Frequency (kHz)</text>')
    items=[('nominal','Nominal','#f9f9fc'),('heavier','Lower level','#6ae0e9'),('lighter','Upper level','#f99879')]
    for i,(tag,title,color) in enumerate(items):
        r,=[v for v in report['rows']if v['case']==tag and v['condition']==('fit'if i==0 else 'held')
            and v['state']=='active' and v['presence_ohm']==12500]
        k=340+i*180
        w.append(f'<path d="M{k} 26h28" stroke="{color}" stroke-width="3"/>')
        w.append(f'<text x="{k+37}" y="32">{title}</text>')
        pairs=list(zip(report['graph_Hz'],r['graph_dB']))
        pairs=[(f,v)for f,v in pairs if f>=80]
        pairs.insert(0,(80,r['delta_dB']['fx_return'][0]))
        pairs.append((20000,r['delta_dB']['fx_return'][-1]))
        xy=' '.join(f'{X(f):.2f},{Y(v):.2f}'for f,v in pairs)
        w.append(f'<polyline points="{xy}" fill="none" stroke="{color}" stroke-width="2.8"/>')
    return '\n'.join(w+['</g></svg>',''])


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    dest=E/'response.svg'
    if '--save' in sys.argv:dest.write_text(graph())
    assert dest.read_text()==graph()
    print('plot.py verified three 780 pF response traces')

