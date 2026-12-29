"""Draw the extracted load samples and calculated power from the checked receipts."""
from pathlib import Path
import json
from math import log10
from html import escape
from hashlib import sha256
import numpy as np

import cajun_fit as fit

E=fit.E
INK='#142e49'
RED='#b13127'
BLUE='#00669f'


def chart(title,unit,ceiling,ticks,lines,points=()):
    def x(hz):return 72.+580.*log10(hz/20.)/3.
    def y(value):return 309.-241.*value/ceiling
    def label(x0,y0,s,fill=INK,size=18,where='middle'):
        return f'<text x="{x0:g}" y="{y0:g}" font-size="{size}" fill="{fill}" text-anchor="{where}">{escape(s)}</text>'
    marks=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 704 409" width="704" height="409" role="img">',
        f'<title>{escape(title)}</title>','<rect width="704" height="409" fill="#f7fbff"/>',
        '<g font-family="Helvetica, Arial, sans-serif" font-variant-numeric="tabular-nums">',
        label(22,34,title,size=22,where='start'),label(655,35,unit,size=20,where='end')]
    for h in (20,50,100,200,500,1000,2000,5000,10000,20000):
        a=x(h)
        marks.append(f'<path d="M{a:.2f} 68V309" stroke="#c8d8e5"/>')
        marks.append(label(a,336,str(h) if h<1000 else f'{h//1000}k',size=18))
    for v in ticks:
        a=y(v)
        marks.append(f'<path d="M72 {a:.2f}H652" stroke="#bccedd"/>')
        marks.append(label(60,a+6,str(v),where='end'))
    marks.append(f'<path d="M72 68V309H652" fill="none" stroke="{INK}" stroke-width="1.5"/>')
    marks.append(label(653,365,'Hz',size=17,where='end'))
    for ix,(name,f,z,color) in enumerate(lines):
        assert min(f)>=20 and max(f)<=20000 and min(z)>=0 and max(z)<ceiling
        coords=' '.join(f'{x(h):.2f},{y(val):.2f}' for h,val in zip(f,z))
        dash=' stroke-dasharray="8 5"' if ix==0 else ''
        marks.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="3.5"{dash}/>')
        leg=25+238*ix
        marks.append(f'<path d="M{leg} 380h30" stroke="{color}" stroke-width="4"{dash}/>')
        marks.append(label(leg+40,386,name,fill=color,where='start'))
    for hz,z in points:
        marks.append(f'<circle cx="{x(hz):.2f}" cy="{y(z):.2f}" r="3.4" fill="{INK}" stroke="white" stroke-width=".8"/>')
    if points:
        marks.extend([f'<circle cx="499" cy="380" r="4" fill="{INK}"/>',label(512,386,'Chart samples',where='start')])
    return '\n'.join(marks+['</g>','</svg>',''])


def main():
    source=E/'cajun-loads.json'
    study=E/'j1-power.json'
    data=json.loads(source.read_text())
    power=json.loads(study.read_text())
    assert sha256(Path(fit.__file__).read_bytes()).hexdigest()==data['hashes']['cajun_fit.py']
    assert sha256(source.read_bytes()).hexdigest()==json.loads((E/'cajun-travel.json').read_text())['hashes'][source.name]
    f=np.geomspace(20.,20000.,1201)
    samples=[(v['Hz'],v['magnitude_ohm']) for s in data['plot_samples'].values() for v in s]
    assert len(samples)==44
    models={m['name']:m for m in data['models']}
    curves=[(name,f,abs(fit.impedance(2j*np.pi*f,models[k])),color) for k,name,color in
            [('nominal','Simple coil',RED),('p30000','30 kHz fit',BLUE)]]
    (E/'driver-impedance.svg').write_text(chart('Ragin Cajun impedance magnitude','Ω',180,range(0,181,30),curves,samples))
    h=power['frequency_Hz']
    s={r['load']:r for r in power['rows'] if r['line']=='220' and r['tap']==8}
    lines=[(label,h,s[k]['mW'],c) for k,label,c in [('rated','8 Ω resistor',RED),('p30000','Ragin Cajun, 30 kHz fit',BLUE)]]
    (E/'driver-power.svg').write_text(chart('Real power at 0.100 mV RMS on J1','mW',40,range(0,41,10),lines))
    print('checked',len(samples),len(h),'sampled frequencies')


if __name__=='__main__':main()
