"""Build a local reading copy from two complete, independently stopped sweeps."""
from pathlib import Path
import csv
import json
import math
import sys
from fit_input import pair, read_frames, save_table


def chart(records):
    rows=records[1:-1]
    ref=records[18]
    def x(f):return 94+988*math.log10(f/20)/3
    def db(r,k):return 20*math.log10(r[k]/ref[k])
    def t(x,y,s,size=18,color='#d9e7f5',anchor='start',bold=400):
        return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" font-weight="{bold}" fill="{color}">{s}</text>'
    gold='#ffcb68'
    blue='#5ce2ec'
    soft='#a7bbd0'
    img=['<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="790" viewBox="0 0 1140 790" role="img"><title>Measured gain and winding voltages relative to 1 kHz</title>',
         '<rect width="1140" height="790" fill="#0a1524"/><g font-family="Arial, sans-serif">',
         t(50,44,'MABLE MATR0206     /     EFFECTS RETURN     /     LOADED SWEEP',17,'#8ac6fa','start',700),
         t(48,92,'Voltage gain relative to 1 kHz',34,'#eff7ff','start',700),
         t(1080,90,'1 kHz     '+format(ref['gain'],'.2f')+'×',25,blue,'end',700)]
    ticks=[20,50,100,200,500,1000,2000,5000,10000,20000]
    for group,top,bottom,keys in [(0,130,350,['gain']),(1,477,678,['input_Vpp','output_Vpp'])]:
        vals=[db(r,k) for k in keys for r in rows]
        span=max(vals)-min(vals)
        step=next(v for v in [0.25,0.5,1,2,3,4,5,8,10,15,20] if span<=5*v)
        if group==0:step=max(step,0.5)
        else:step=max(step,2)
        low=step*math.floor(min(min(vals),-step)/step)
        high=step*math.ceil(max(max(vals),step)/step)
        def y(v):return bottom-(v-low)/(high-low)*(bottom-top)
        for f in ticks:
            img.append(f'<path d="M{x(f)} {top}V{bottom}" stroke="#2b415a"/>')
            label=str(f) if f<1000 else f'{f//1000}k'
            img.append(t(x(f),bottom+31,label,17,soft,'middle'))
        for i in range(round((high-low)/step)+1):
            v=low+i*step
            stroke='#567491' if v==0 else '#344960'
            img.append(f'<path d="M94 {y(v)}H1082" stroke="{stroke}"/>')
            img.append(t(78,y(v)+6,f'{v:+g}' if v else '0',17,soft,'end'))
        img.append(t(28,top-12,'dB',16,soft))
        for k in keys:
            color=gold if k=='input_Vpp' else blue
            line=' '.join(f'{x(r["hz"]):.2f},{y(db(r,k)):.2f}' for r in rows)
            dash='stroke-dasharray="9 6"' if k=='input_Vpp' else ''
            img.append(f'<polyline points="{line}" {dash} stroke="{color}" fill="none" stroke-width="3.2" stroke-linejoin="round"/>')
            for r in rows:
                yy=db(r,k)
                rr=5.7 if k=='gain' else 4
                tag='class="point" data-step="'+r['step']+'"'
                fill='#0a1524' if min(r['input_count'],r['output_count'])==1 else color
                img.append(f'<circle {tag} cx="{x(r["hz"])}" cy="{y(yy)}" r="{rr}" fill="{fill}" stroke="{color}" stroke-width="1.8"><title>{r["hz"]:g} Hz  {yy:+.2f} dB</title></circle>')
    img+= [t(48,436,'Winding voltages relative to 1 kHz',25,'#eff7ff','start',700),
           '<path d="M717 427H747" stroke="#ffcb68" stroke-dasharray="7 4" stroke-width="3"/>',
           t(760,433,'Input',19,gold),'<path d="M882 427H912" stroke="#5ce2ec" stroke-width="3"/>',
           t(925,433,'Loaded output',19,blue),
           t(587,758,'Frequency (Hz)',19,'#eff7ff','middle',700),
           t(48,758,'Open circles · one distinct screen',16,soft),
           t(1082,758,'Fixed generator · 200 mVpp',16,soft,'end'),'</g></svg>']
    return ''.join(img)


def report(base):
    out=base.parent/'output-sweep'
    for folder in (out,base):
        status=json.loads((folder/'independent.jsonl').read_text())
        assert [x['outputOn'] for x in status['reading']]==[False,False]
        assert [x['outputOn'] for x in json.loads((folder/'after.json').read_text())]==[False,False]
        assert len(list(folder.glob('??-?.png')))==99
        assert (folder/'readings.log').read_text().count('Complete ')==33
    assert (base/'schedule.csv').read_bytes()==(out/'schedule.csv').read_bytes()
    frames=read_frames(base)
    data=pair(frames,out/'output-levels.csv')
    save_table(base/'input-screen-fits.csv',frames)
    save_table(base/'paired-levels.csv',data)
    assert len(data)==33 and len(set(r['hz'] for r in data))==31
    assert all(data[i]['hz']==1000 for i in (0,18,32))
    for d in data:
        print(d['step'],'%g Hz   %.2fmVpp  %.4fVpp  %.3fx   %+.3fdB    N%d'%(d['hz'],d['input_Vpp']*1e3,d['output_Vpp'],d['gain'],d['relative_dB'],d['input_count']))
    svg=chart(data)
    (base/'gain.svg').write_text(svg)
    page=Path(__file__).with_name('gain-template.html').read_text()
    (base/'index.html').write_text(page.replace('<!--chart-->',svg).replace('/*records*/',json.dumps(data,allow_nan=False)))


if __name__=='__main__':
    report(Path(sys.argv[1]))

