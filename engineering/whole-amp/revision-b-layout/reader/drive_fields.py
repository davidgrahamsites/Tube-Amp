"""Prepare the B1 Drive comparison from checked contours. Keep circuit and display logic separate."""
from pathlib import Path
import base64
from hashlib import sha256
import json
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
E=HERE.parent/'evidence'
RECT=(207,32,255,108)
MODELS=(
  ('Saved B1','thermal-target_leads-1'),
  ('Copper only','thermal-spread_pair-1'),
  ('Split R22','gap-split-target-1'),
  ('Both pairs','gap-both-target-1'),
  ('Both pairs and C141 moved','gap-film-target-1'),
  ('C141 moved. Restricted air','gap-film-shielded-1'))
REFS=('R22','R145','C141','R21','R146')
OUT=E/'drive-fields.js'


def sha(p):return sha256(p.read_bytes()).hexdigest()
def read(f):return json.loads((E/(f+'.json')).read_text())


def encode(a):
    # A fixed region at 1 mm per pixel. Reserve zero for a cutout.
    x,y,u,v=RECT
    assert a.shape==(118,398)
    q=a[y:v,x:u]
    assert np.nanmin(q)>0 and np.nanmax(q)<655
    z=np.rint(np.nan_to_num(q)*100).astype('<u2')
    assert np.nanmax(abs(q.astype(float)-z*.01))<.0051
    return base64.b64encode(z.tobytes()).decode('ascii')


def case(label,name):
    base=name+'-325-drive-64'
    p=E/(base+'.npz')
    d=read(base)
    assert not d['release'] and not d['hardware_verified']
    geom=read('main-geometry')['parts']
    if name.startswith('thermal'):
        assert d['contours_hash']==sha(p)
        assert d['input']['index']==325 and d['input']['amplifier']=='drive'
        assert abs(d['conservation_error_W'])<1.e-6
        body=d['devices']
        board=d['board']['main']
        tag='main_'
        probe=None
    else:
        assert d['contours']=={'path':p.name,'sha256':sha(p)}
        assert d['circuit']['index']==325 and d['circuit']['amplifier']=='drive'
        if '-film-' in name:
            assert d['board']['pcb']==read('drive-pairs-check')['replayed_pcb']
        geom.update(d['geometry'])
        q,=[v for v in d['tests'] if v['trial']=='leads']
        assert abs(q['balance_W'])<1.e-6
        body=q['parts']
        board=q['boards']['main']
        tag='leads_'
        probe=q['capacitor']['probe_C']
    items=[]
    for k in REFS:
        if k not in geom:continue
        pads=[[float(x),float(y),float(w)]for _,_,x,y,w,*_ in geom[k]['pads']]
        assert len(pads)==2 and pads[0][1]==pads[1][1]
        rec=dict(ref=k,pads=pads)
        if k!='C141':
            rec.update(C=body[k]['body_C'],W=body[k]['power_W'])
        items.append(rec)
    sides={}
    with np.load(p,allow_pickle=False) as a:
        for side in ('front','back'):
            q=a[tag+side]
            b=board[side]
            assert abs(float(np.nanmax(q))-b['peak_C'])<.0002
            sides[side]=dict(grid=encode(q),peak=b['peak_C'],xy=b['xy_mm'])
    return dict(label=label,sides=sides,items=items,probe=probe,source=base+'.json',
                sha256=sha(p.with_suffix('.json')))


def main(check):
    rows=[case(label,name)for label,name in MODELS]
    for rec in rows:
        for group,power in [(('R22','R145'),.38060947),(('R21','R146'),.19890685)]:
            assert abs(sum(p['W']for p in rec['items']if p['ref'] in group)-power)<1.e-6
    data=dict(rect=RECT,rows=rows)
    script='window.driveFields = '+json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)+';\n'
    if check:assert OUT.read_text()==script
    else:OUT.write_text(script)
    print('drive_fields.py',len(rows),'models',len(script),'characters')


if __name__=='__main__':main('--check' in sys.argv)
