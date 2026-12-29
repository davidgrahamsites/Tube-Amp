"""Collect the isolated lead trials. Keep temperature and maximum pad cells distinct."""
from pathlib import Path
import json
import sys
from hashlib import sha256
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'heat'))
import lead_law as law

E=HERE.parent/'evidence'
OUT=E/'lead-choices.js'
PARAM=['effective_W_mK','diameter_mm','lift_mm','series_K_W']
CONTROL=(50.,.55,1.,0.)
FOCUS=('target','shielded')
GRIDS=(.5,1.,2.)


def data(mode,pitch):
    path=E/f'lead-ports-{mode}-{pitch:g}.json'
    blob=path.read_bytes()
    d=json.loads(blob)
    assert not d['release'] and not d['hardware_verified']
    assert (d['mode'],d['grid_mm'],d['order'],d['signal'])==(mode,pitch,law.NAMES,'325-drive-64')
    base=d['basis']
    tests=d['summary']['tests']
    assert d['summary']==law.sweep(base) and len(tests)==135
    assert all(sha256((E.parent.parent/f).read_bytes()).hexdigest()==h for f,h in d['inputs'].items())
    assert all(upper['difference_K']<1.e-4 and abs(upper['energy_error_W'])<1.e-6 for upper in d['direct'])
    assert len(d['direct'])==2
    assert all(abs(k-15.24)<1.e-8 for k in (u['pitch_mm']for u in base['geometry']))
    assert all((u['D_mm'],u['L_mm'])==(3.9,9.)for u in base['geometry'])
    lines=[]
    for t in tests:
        keys=tuple(t['choice'][k]for k in PARAM)
        temperature=t['body_C']+t['pads_C']+[t['film_anchor_C']]+t['film_leads_C']
        assert len(temperature)==15 and min(temperature)>69.
        if keys==CONTROL:
            assert max(abs(np.array(base['base_C'])-temperature))<1.e-8
        assert max(t['lead_W_K'])-min(t['lead_W_K'])<1.e-10
        for j,(flow,pad)in enumerate(zip(t['lead_W'],t['pads_C'],strict=True)):
            assert abs((t['body_C'][j//2]-pad)*t['lead_W_K'][j//2]-flow)<1.e-10
        lines.append(dict(k=keys,body=t['body_C'],pads=t['pads_C'],lead=t['lead_W'],
                     film=t['film_anchor_C'],g=t['lead_W_K'][0]))
    assert len(set(x['k']for x in lines))==135
    return dict(file=path.name,sha256=sha256(blob).hexdigest(),mode=mode,h=pitch,table=lines,
                direct_K=max(q['difference_K']for q in d['direct']),power=d['power_W'])


def make(grids=GRIDS):
    models=[data(m,h)for h in grids for m in FOCUS if h!=2 or m=='target']
    for m in models:
        assert [x['k']for x in m['table']]==[x['k']for x in models[0]['table']]
        assert m['power']==models[0]['power']
    record=dict(names=law.NAMES,choices=[law.TRIALS,law.WIRES,law.LIFT,law.ENDS],
            installed=False,release=False,models=models,code=sha256(Path(__file__).read_bytes()).hexdigest())
    print('lead_choices.py',len(models)*135,max(x['direct_K']for x in models))
    return 'window.driveLeads='+json.dumps(record,separators=(',',':'),allow_nan=False)+';\n'


if __name__=='__main__':
    if '--pilot'in sys.argv:make((1.,2.))
    else:
        s=make()
        if '--check'in sys.argv:assert OUT.read_text()==s
        else:OUT.write_text(s)
