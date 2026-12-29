"""Repeat native Power checks for the single-route correction. Keep the comparison data."""
from unittest.mock import patch
import native_readback as native
from native_readback import HERE,L,E,MATED,HOLD,sha,read,sys,json,Path
APPROVED=E/'revised.json'
VERIFIED=E/'power-positions.json'
FILE=E/'revised-power.json'
GEO=E/'revised-geometry.json'


def check():
    doc=read(APPROVED)
    assert doc['control']==sha(native.SIGNED)and all(sha(L/k)==v for k,v in doc['correction_inputs'].items())
    assert all(sha(MATED/k)==v for k,v in doc['candidate'].items())
    base=read(native.AUDIT)
    amendments=read(VERIFIED)
    assert amendments['parent']==sha(native.AUDIT)
    assert all(amendments[k]==base[k]for k in ('moves','no_connects'))
    assert amendments['candidate']==doc['boards']['power']['board_hash']
    before=native.COUNT['power']
    after=before[:4]+(before[4]-1,)+before[5:]
    with patch.multiple(native,AUDIT=VERIFIED,SIGNED=APPROVED,COUNT={'power':after}):
        report=native.inspect('power',doc)
    result=report['power-audit']
    geo=report['power-geometry']
    assert geo['parts']==read(E/'power-geometry.json')['parts']
    prior=read(E/'power-audit.json')
    assert all(prior[k]==result[k]for k in ['all_pads','numbered_pads','explicit_no_connect','parts','vias'])
    prior_fill={(s['name'],s['layer']):s['filled_mm2']for s in prior['planes']}
    filled={(s['name'],s['layer']):s['filled_mm2']for s in result['planes']}
    assert set(prior_fill)==set(filled)
    changed=[(k[0],k[1],prior_fill[k],v)for k,v in filled.items()if v!=prior_fill[k]]
    assert changed and all(name=='+5V'for name,*_ in changed),changed
    result.update(previous=sha(E/'power-audit.json'),reader=sha(Path(__file__)),zone_changes=changed)
    print('corrected_readback.py',changed)
    return {FILE:result,GEO:geo}


if __name__=='__main__':
    assert __debug__
    for path,data in check().items():
        raw=json.dumps(data,allow_nan=False,sort_keys=True,indent=1)+'\n'
        if '--check'not in sys.argv:path.write_text(raw)
        assert path.read_text()==raw
