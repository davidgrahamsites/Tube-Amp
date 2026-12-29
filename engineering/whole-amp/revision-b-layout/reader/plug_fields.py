"""Publish aligned front and back cells and the four-diode heat comparison for offline use."""
from pathlib import Path
import base64
import json
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'heat'))
import plug_review as study
from plug_review import E,DICE,read,sha

REFS=(*DICE,'C29','C30','R503','J1109','J1106','J1107','J1110','D7')
RECT=(120,0,276,104)
OUT=E/'plug-fields.js'
NAMES={'old':'Saved B1','plug':'Plug clearance','spread':'Plug and wider copper'}
LABELS={'453-drive-64':'242 V · Drive','325-drive-64':'220 V · Drive','102':'132 V · reference'}


def frame(a,h,peak):
    x,y,u,v=(int(m/h) for m in RECT)
    z=a[y:v,x:u].astype(float)
    assert z.shape==(v-y,u-x) and np.nanmax(z)<200 and np.nanmin(z)>60
    mask=np.isfinite(z)
    q=np.rint(np.where(mask,z*100,65535)).astype('<u2')
    assert np.nanmax(abs(z-q.astype(float)*.01))<=.005001
    px,py=peak['xy_mm']
    inside=x*h<=px<u*h and y*h<=py<v*h
    xy=[px-x*h,py-y*h] if inside else None
    if xy:assert abs(np.nanmax(z)-peak['peak_C'])<.00002
    return dict(w=u-x,h=v-y,raw=base64.b64encode(q.tobytes()).decode(),
                peak=peak['peak_C'],xy=xy,globalXY=peak['xy_mm'])


def one(data,h):
    source=E/data['file']
    row=data['rows'][1]
    assert row['trial']=='scaled'
    with np.load(source.with_suffix('.npz'))as z:
        fields={k:frame(a,h,row[k])for a,k in zip(z['scaled'],('front','back'),strict=True)}
    return dict(file=source.name,fields=fields,body={**row['diode_C'],'R503':row['R503_C']},
                land=row['land_C'],peak=row['power_peak_C'],copper_mW=1000*row['copper_W'])


def build():
    data=read(study.DEST)
    assert study.build()==data
    models=[]
    for name,path in study.FOLDERS.items():
        geo=read(path/'power-geometry.json')
        assert geo['pcb_hash']==data['layouts'][name]
        boxes={k:geo['parts'][k]['box']for k in REFS}
        models.append(dict(name=NAMES[name],key=name,boxes=boxes,hash=geo['pcb_hash']))
    cases=[]
    for d in data['runs']:
        if d['h']>1:continue
        mode='Target'if d['mode']=='target'else'Restricted'
        name=f"{LABELS[d['signal']]} · {mode} · {d['h']:g} mm"
        group=[one(d['layouts'][k],d['h']) for k in study.FOLDERS]
        cases.append(dict(label=name,mode=mode,step=d['h'],layouts=group))
    result=dict(models=models,rect=RECT,cases=cases,hash=sha(study.DEST))
    assert len(cases)==8
    return 'window.plugFields='+json.dumps(result,allow_nan=False,separators=(',',':'))+';\n'


if __name__=='__main__':
    s=build()
    if '--check'in sys.argv:assert s==OUT.read_text()
    else:OUT.write_text(s)
    print('plug_fields.py',len(s),sha(OUT))
