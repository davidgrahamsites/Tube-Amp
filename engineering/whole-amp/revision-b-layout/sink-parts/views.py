"""Build an offline switch between the saved plate studies. Draw envelopes only."""
import json
import sys
from pathlib import Path
from baseline import read,STUDY

ROOT=Path(__file__).resolve().parent/'evidence'


def drawing(name,design,fit):
    # X follows the face of the tray. The plate height is a trial location.
    label=design['fit']['centers']
    def box(x,y,w,h,c,fill,extra=''):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" stroke="{c}" fill="{fill}" stroke-width=".38" {extra}/>'
    def word(x,y,text,tint='#f5fbff',size=4.55):
        return f'<text text-anchor="middle" x="{x}" y="{y}" font-size="{size}" fill="{tint}" font-family="Arial,sans-serif" font-weight="bold">{text}</text>'
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="280 -9 158 107" role="img">',
         '<title>'+name.title()+' plates inside the existing envelopes. Dashed lines mark tab positions in X.</title>',
         box(280,-9,158,107,'#000','#000')]
    for key in ('SK426','SK624'):
        x,_,r,_=fit['boxes_mm'][key]
        a=label[key]
        left,right=a['x_mm']
        l,h=a['z_mm']
        pw,ph=a['pad_mm']
        out.extend([word((x+r)/2,-2,key+' envelope'),
             box(x,5,r-x,75,'#fdfdfd','none'),
             box(left,85-h,right-left,h-l,'#60b6ff','#153c65'),
             box((left+right-pw)/2,42.5-ph/2,pw,ph,'#54eff1','#12636f')])
    for t,x in fit['tab_axes_mm'].items():
        out.extend([f'<path d="M{x} 3V84" stroke="#ffbe63" stroke-dasharray="1.5 1" stroke-width=".42"/>',
          word(x,89,t,'#ffbe63',4.75),word(x,94.4,str(x),'#ffddad',4.05)])
    return '\n'.join(out+['</svg>',''])


def products():
    data=read(ROOT/'result.json')
    fit=read(STUDY)['physical']
    rows={}
    for style,trial in data['bridges'].items():
        yield style+'.svg',drawing(style,trial,fit)
        fine=trial['models'][-1]
        rows[style]=fine['models']
    yield 'choices.js','window.thermalParts='+json.dumps(rows,allow_nan=False,separators=(',',':'))+';\n'


if __name__=='__main__':
    for name,txt in products():
        path=ROOT/name
        if '--save' in sys.argv:path.write_text(txt)
        assert path.read_text()==txt
        print('views.py',name,len(txt))
