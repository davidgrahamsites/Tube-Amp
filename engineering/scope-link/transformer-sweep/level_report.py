from pathlib import Path
from csv import DictReader
import sys
def load(root,sub):
    rows=list(DictReader((root/sub/'levels.csv').open()))
    return [{k:(float(v) if v and k!='step' else v) for k,v in row.items()} for row in rows]
def plots(a,b,top):
    s=['<svg viewBox="0 0 820 350" role="img" aria-label="Input harmonics versus generator amplitude at two vertical ranges"><rect width="820" height="350" fill="#10253d"/>']
    X=lambda v:74+2.17*(v-50)
    Y=lambda v:290-67*v
    def label(x,y,t,col='#d7e5fa',anchor='middle'):
        s.append(f'<text x="{x}" y="{y}" font-size="15" fill="{col}" text-anchor="{anchor}">{t}</text>')
    for v in [0,1,2,3]:
        s.append(f'<path d="M74 {Y(v)} H783" stroke="#3f546c"/>')
        label(52,Y(v)+5,f'{v}%')
    for v in range(50,351,50): label(X(v),313,v)
    label(415,338,'Generator setting in mVpp')
    for data,color,name,x in [(a[1:9],'#fec36f','100 mV/div',158),(b[1:6]+[top],'#63dfea','50 mV/div',342)]:
        label(x,31,name,color)
        points=' '.join('%g,%g'%(X(i['set_mVpp']),Y(i['h2_10_pct'])) for i in data)
        s.append(f'<polyline points="{points}" stroke="{color}" stroke-width="2.8" fill="none"/>')
        for i in data:
            s.append(f"""<circle cx="{X(i['set_mVpp'])}" cy="{Y(i['h2_10_pct'])}" r="4.4" fill="{color}"><title>{i['set_mVpp']:.0f} mVpp — {i['h2_10_pct']:.3f}%</title></circle>""")
    return ''.join(s)+'</svg>'
def summary(a,b,c):
    out=''
    for location,rows in [('',a),('range/',b),('target/',c)]:
        for i in rows:
            if not i['set_mVpp']: continue
            link=location+i['step']+'.png'
            out+=f"""<tr><td><a href="{link}">{location or 'main/'}{i['step']}</a></td><td>{i['set_mVpp']:.0f}</td><td>{50 if location else 100}</td><td>{i['us_per_div']:.0f}</td><td>{i['lcd_mVrms']:.2f}</td><td>{i['tracking_dB']:+.3f}</td><td>{i['h2_5_pct']:.3f}</td><td>{i['h2_10_pct']:.3f}</td></tr>\n"""
    return out
def write(root):
    a,b,c=[load(root,p) for p in ('','range','target')]
    top=c[4]
    template=Path(__file__).with_name('levels.html').read_text()
    vals=dict(chart=plots(a,b,top),rows=summary(a,b,c),rms=f"{top['lcd_mVrms']:.1f}",harm=f"{top['h2_10_pct']:.2f}",
              lo=f"{top['min_pct']:.2f}",hi=f"{top['max_pct']:.2f}",win=f"{top['window_pct']:.2f}",
              n=str(sum(int(i['n']) for i in a+b+c)))
    for k,v in vals.items(): template=template.replace('@@'+k+'@@',v)
    assert '@@' not in template
    (root/'index.html').write_text(template)
if __name__=='__main__':write(Path(sys.argv[1]))
