"""Build the FB-481 bench record from verified differential fits."""
import sys,csv
from pathlib import Path
from math import log10


def graph(rows):
    s=['<svg viewBox="0 0 880 332" role="img" aria-label="Change in voltage gain with input at 1 kHz, relative to 200 millivolts peak to peak generator drive">']
    X=lambda x:70+7.34*x
    Y=lambda y:110-140*y
    def label(x,y,txt,col='#dceaf8',a='middle'):
        s.append(f'<text x="{x}" y="{y}" font-size="15" text-anchor="{a}" fill="{col}">{txt}</text>')
    for db in [.5,0,-.5,-1]:
        y=Y(db)
        color='#e4976a' if db==-1 else '#35536f'
        s.append(f'<path d="M70,{y} H843" stroke="{color}"/>')
        label(58,y+5,('%+.1f'%db).replace('-','−'),'#dae7f9','end')
    for x in range(0,101,20): label(X(x),281,str(x))
    label(450,314,'Winding input in mV RMS')
    label(52,21,'dB')
    label(454,240,'1 dB below reference gain','#ffb787')
    for name,y,points,color in [('500 mV/div',172,rows[1:6],'#ffd190'),('1 V/div',192,rows[7:14],'#65dfeb')]:
        label(145,y,name,color)
        coords=' '.join('%g,%g'%(X(p['input_mVrms']),Y(p['relative_dB'])) for p in points)
        s.append(f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{coords}"/>')
        for p in points:
            s.append(f"""<circle cx="{X(p['input_mVrms'])}" cy="{Y(p['relative_dB'])}" r="4.3" fill="{color}"><title>{p['input_mVrms']:.2f} mV RMS, {p['relative_dB']:+.3f} dB</title></circle>""")
    return ''.join(s)+'</svg>'


def build(base):
    data=list(csv.DictReader((base/'results.csv').open()))
    rows=[{k:(v if not v or k in ['step','file','input_step','run'] else float(v)) for k,v in r.items()} for r in data]
    assert len(rows)==24
    ref,top,repeat=rows[8],rows[13],rows[21]
    assert ref['mVpp']==200 and top['mVpp']==repeat['mVpp']==358 and repeat['us']==500
    tr=[]
    for r in rows:
        link=r['run']+'/'+r['file']
        label=r['run']+'/'+r['step']
        v=lambda key,fmt: format(r[key],fmt) if r.get(key)!='' else '—'
        tr.append(f"""<tr><td><a href="{link}">{label}</a></td><td>{r['us']:.0f}</td><td>{r['mVpp']:.0f}</td><td>{v('input_mVrms','.2f')}</td><td>{r['Vrms']:.4f}</td><td>{v('gain','.2f')}</td><td>{v('relative_dB','+.3f')}</td><td>{v('H2_10_pct','.2f')}</td><td>{r['n']:.0f}</td></tr>""")
    result=Path(__file__).with_name('output-levels.html').read_text()
    vals=dict(rows=''.join(tr),graph=graph(rows),repeat=f"{repeat['Vpp']:.3f}",
              count=str(int(sum(r['n'] for r in rows))),change=f"{20*log10(top['Vrms']/ref['Vrms']):.2f}",
              spread=f"{max(abs(20*log10(rows[i]['Vrms']/rows[j]['Vrms'])) for i,j in [(7,17),(8,16),(10,15),(12,14)]):.2f}")
    for k,v in vals.items():result=result.replace('@@'+k+'@@',v)
    assert '@@' not in result
    (base/'index.html').write_text(result)


if __name__=='__main__':build(Path(sys.argv[1]))
