"""Provide the fitted two-can endpoints to the reader. No network requests at view time."""
from pathlib import Path
from hashlib import sha256
import json
import sys

E=Path(__file__).resolve().parents[1]/'evidence'
SOURCE=E/'can-limits.json'
OUTPUT=E/'can-display.js'


def render():
    raw=SOURCE.read_bytes()
    d=json.loads(raw)
    assert not d['release'] and not d['hardware_verified'] and len(d['models'])==22
    assert d['trials']==3564
    items=[]
    for model in d['models']:
        q=model['input']
        assert len(model['trials'])==81 and q['air_C']==70.
        assert q['sha256']==sha256((E/q['file']).read_bytes()).hexdigest()
        for i in [0,1]:
            assert abs(sum(q['theta'][i][j]*q['base_W'][j]for j in (0,1))+q['empty_K'][i]-q['rise_K'][i])<1.e-9
        items.append(q)
    active=[i for i,d in enumerate(items)if d['layout']=='clearance' and d['mode']=='target']
    assert len(active)==1
    trial=d['models'][0]['trials']
    out=dict(stamp=sha256(raw).hexdigest(),trial=items,active=active[0],G=d['paths_W_K'],
             check_A=d['leakage_test_A'],limit=d['reference_C'],release=False,hardware_verified=False,
             esr=sorted(set(v['esr']for v in trial)),lead=sorted(set(v['lead']for v in trial)))
    return 'window.canModels='+json.dumps(out,allow_nan=False,separators=(',',':'))+';\n'


if __name__=='__main__':
    value=render()
    if '--check'in sys.argv:assert OUTPUT.read_text()==value
    else:OUTPUT.write_text(value)
    print('can_fields.py',len(value),'bytes')
