"""Draw actual Siglent voltage readings on a logarithmic frequency axis."""
import csv, math, sys, subprocess
from pathlib import Path
from xml.sax.saxutils import escape

def plot(root):
    with (root/'sweep.csv').open() as file:
        rows = [{k:float(v) for k,v in row.items()} for row in csv.DictReader(file)]
    if len(rows) != 31: raise ValueError('Need the full sweep')
    ref = next(r['mean_mVpp'] for r in rows if r['rigol_Hz']==1000)
    low = min(r['min_mVpp'] for r in rows)
    high = max(r['max_mVpp'] for r in rows)
    lo = min(196, 2*math.floor(low/2)-2)
    hi = max(208,2*math.ceil(high/2)+2)
    x = lambda hz: 100 + 1020*math.log10(hz/20)/3
    y = lambda v: 170 + 360*(hi-v)/(hi-lo)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="650" viewBox="0 0 1240 650">',
           '<rect width="1240" height="650" fill="#0a1929"/>']
    put = svg.append
    def label(xx,yy,value,size=18,col='#bacddd',anchor='start',weight=400):
        put(f'<text x="{xx}" y="{yy}" font-family="Helvetica Neue, Arial, sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{col}">{escape(str(value))}</text>')
    def line(a,b,c,d,col='#263b50',width=1,dash='none'):
        put(f'<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" stroke="{col}" stroke-width="{width}" stroke-dasharray="{dash}"/>')
    blue='#55e0da'
    amber='#ffc37d'
    white='#f1f7fc'
    label(53,51,'Direct BNC sweep',35,white,weight=700)
    label(53,85,'Rigol DG1022 CH1   →   Siglent SDS1062CM CH1     ·     Sine, 0 V offset, High Z     ·     DC coupling',21)
    label(1180,48,'20 Hz – 20 kHz',25,blue,'end',600)
    label(55,143,'mVpp',18,white,weight=600)
    label(1185,143,'dB re 1 kHz',18,white,'end',600)
    for a,b,title,col in [(228,261,'Mean of 3',blue),(475,508,'Reading range','#84aada'),(744,777,'Rigol setting  200 mVpp',amber)]:
        line(a,136,b,136,col,3,'7 4' if col==amber else 'none')
        if col==blue: put(f'<circle cx="{(a+b)/2}" cy="136" r="5" fill="{blue}"/>')
        label(b+13,143,title,18,white)
    for v in range(lo,hi+1,2):
        line(100,y(v),1120,y(v))
        label(81,y(v)+7,v,19,white,'end')
        db=20*math.log10(v/ref)
        label(1140,y(v)+7,'0.00' if abs(db)<.001 else f'{db:+.2f}',18)
    for hz in [20,30,40,50,60,70,80,90,100,200,300,400,500,600,700,800,900,1000,2000,3000,4000,5000,6000,7000,8000,9000,10000,20000]:
        tick=hz in [20,50,100,200,500,1000,2000,5000,10000,20000]
        line(x(hz),170,x(hz),530,'#30465d' if tick else '#192f43')
        if tick: label(x(hz),566,str(hz) if hz<1000 else str(hz//1000)+'k',19,white,'middle')
    line(100,y(200),1120,y(200),amber,2.2,'9 6')
    path=' '.join('%.2f,%.2f'%(x(r['rigol_Hz']),y(r['mean_mVpp'])) for r in rows)
    put(f'<polyline points="{path}" stroke="{blue}" stroke-width="3.5" fill="none" stroke-linejoin="round"/>')
    for r in rows:
        xx = x(r['rigol_Hz'])
        a,b = y(r['min_mVpp']),y(r['max_mVpp'])
        if a!=b:
            line(xx,a,xx,b,'#84aada',2.6)
            for t in [a,b]: line(xx-6,t,xx+6,t,'#84aada',2.6)
        put(f'<circle cx="{xx}" cy="{y(r["mean_mVpp"])}" r="5.9" fill="{blue}" stroke="#0a1929" stroke-width="1.7"/>')
    label(610,613,'Generator frequency (Hz)   ·   Logarithmic scale',20,anchor='middle')
    put('</svg>')
    subprocess.run(['rsvg-convert','--width','1860','-o',str(root/'sweep.png')],input=''.join(svg).encode(),check=True)
if __name__=='__main__':
    plot(Path(sys.argv[1]))
