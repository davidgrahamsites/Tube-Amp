"""Read only the existing 17 matched heat cases for each layout. Do not start a solve."""
from pathlib import Path
from hashlib import sha256
import sys,json
HERE=Path(__file__).resolve().parent
OUT=HERE/'evidence/comparison.json'
POWER={'film':'38612d0dcb10','return':'d07216f255a5','ladder':'7304983a0551',
    'direct':'f5e109f65fd7','audio':'aaf3772c340d'}
def read(p):return json.loads(p.read_bytes())
def digest(p):return sha256(p.read_bytes()).hexdigest()


def compare(folder):
    cases=sorted(f.name for f in (folder/'direct').glob('case-*.json'))
    assert len(cases)==17
    rows={}
    for fname in cases:
        snapshot={}
        before=None
        for key,stamp in POWER.items():
            file=folder/key/fname
            data=read(file)
            assert data['boards']['power'].startswith(stamp)
            assert not any(data[k]for k in ('hardware_verified','release','operation_authorized'))
            assert data['fields_hash']==digest(file.with_suffix('.npz'))
            r=data['result']
            assert abs(r['conservation_error_W'])<1.e-6
            inputs=(data['boards']['main'],data['boards']['reverb'],data['step_mm'],data['mode'],
                    data['state'],data['circuit'],r['case'],r['condition'],r['lead_case'])
            if before is None:before=inputs
            else:assert inputs==before,(key,fname)
            p=r['board']['power']
            snapshot[key]=dict(input_case=data['circuit'],case_hash=digest(file),field_hash=data['fields_hash'],power_hash=data['boards']['power'],
                front_C=p['front']['peak_C'],back_C=p['back']['peak_C'],R525_C=r['land_C']['R525']['peak_C'],
                copper_W=r['watts']['copper_local'],balance_W=r['conservation_error_W'])
        rows[fname[5:-5]]=snapshot
    groups={}
    for a,b in [('film','return'),('film','ladder'),('film','direct'),('direct','audio'),('film','audio')]:
        group={}
        for name in ('front_C','back_C','R525_C','copper_W'):
            diff={k:v[b][name]-v[a][name]for k,v in rows.items()}
            low,high=min(diff,key=diff.get),max(diff,key=diff.get)
            group[name]=dict(low=[low,diff[low]],high=[high,diff[high]],lower=sum(x<0 for x in diff.values()))
        groups[a+'_'+b]=group
    return dict(heat_cases=17,variants=5,source='Shared 17-case comparison only. Original heat inputs.',
        rows=rows,differences=groups,hardware_verified=False,release=False,operation_authorized=False)


if __name__=='__main__':
    assert __debug__
    results=compare(Path(sys.argv[1])/'board')
    if '--check'in sys.argv:assert read(OUT)==results
    else:OUT.write_text(json.dumps(results,indent=1,allow_nan=False)+'\n')
    print('pilot_comparison.py 17 inputs, 85 readbacks',results['differences']['film_audio'])
