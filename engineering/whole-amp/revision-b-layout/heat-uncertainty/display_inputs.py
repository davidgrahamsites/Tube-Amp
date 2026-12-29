"""Publish the sensitivity examples only after rebuilding each rise from its signed coefficient file."""
from pathlib import Path
import json,sys
from hashlib import sha256
import numpy as np
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
read=lambda f:json.loads(f.read_bytes())
sha=lambda f:sha256(f.read_bytes()).hexdigest()
SRC=E/'inputs.json'
MEASURE=E/'response-trials.json'
TARGET=E/'sensitivity.js'


def publication():
    a,r=read(SRC),read(MEASURE)
    assert a['boards']==r['boards'] and not a['simultaneous_operation']
    assert sha(SRC)==r['source'] and r['runs']==152 and r['responses']==224
    assert r['tool']==sha(HERE/'trial_effects.py')
    assert not any(r[k]for k in ['hardware_verified','release','operation_authorized'])
    trials={q['name']:q for q in a['trials']}
    assert len(trials)==38
    for group in r['cases']:
        file=E/group['file']
        assert group['receipt']==sha(file)
        packed=read(file)
        assert packed['matrix_hash']==sha(file.with_suffix('.npz'))
        fields=packed['details']
        assert len(fields['ports'])==56 and set(group['units'])==set(fields['ports'])
        assert set(trials)=={q['tag']for q in group['trials']}
        with np.load(file.with_suffix('.npz'),allow_pickle=False)as raw:
            matrix=raw['K_W']
        for n,source in enumerate(fields['ports']):
            own=matrix[n,fields['outputs'].index(source)]
            assert abs(own-group['units'][source]['direct_K_W'])<1.e-10
            assert abs(own*group['units'][source]['additional_mW_per_K']-1000)<1.e-8
        for trial in group['trials']:
            detail=trials[trial['tag']]
            loss=np.array([detail['watts'].get(k,0.)for k in fields['ports']])
            temps=loss@matrix
            assert abs(trial['rise_K']-max(temps))<1.e-10
            assert fields['outputs'][int(temps.argmax())]==trial['high']
            assert abs(loss.sum()-trial['total_W'])<1.e-12
    return dict(cases=r['cases'],ports=a['ports'],trials=trials,boards=r['boards'],
                source=sha(SRC),response=sha(MEASURE),tool=sha(Path(__file__)))


if __name__=='__main__':
    assert __debug__
    doc=publication()
    raw='window.RiseInputs='+json.dumps(doc,sort_keys=True,allow_nan=False,separators=(',',':'))+';\n'
    if '--check'not in sys.argv:TARGET.write_text(raw)
    assert raw==TARGET.read_text()
    print('display_inputs.py',len(doc['cases']),len(doc['ports']),len(doc['trials']))
