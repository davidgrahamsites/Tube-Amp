"""Pack only the two local surfaces and contact response. Keep all export checks offline."""
from pathlib import Path
import sys
import json
import review_fields as fields
from review_fields import E,sha,read,plan
import can_sides as side
import can_review as rev

OUT=E/'reservoir-inputs.js'


def prepare(grids):
    pilot=len(grids)<2
    if pilot:
        d=rev.run(grids)
        q=side.overview([side.compare(r)for r in d['rows']])
    else:
        d,q=read(rev.OUT),read(side.OUT)
        assert q['inputs'][rev.OUT.name]==sha(rev.OUT)
        assert all(sha(E.parent/'heat'/k)==v for k,v in d['inputs'].items())
        assert all(sha(E.parent/'heat'/k)==v for k,v in q['inputs'].items()if k!=rev.OUT.name)
    assert d['trials']==len(grids)*7776 and q['trials']==len(grids)*38880
    assert not any(x['release']or x['hardware_verified']for x in (d,q))
    rows={}
    for r,p in zip(d['rows'],q['rows'],strict=True):
        assert r['file']==p['file'] and r['stamp']==p['stamp']==sha(E/r['file'])
        assert (r['tag'],r['mm'],r['mode'])==(p['signal'],p['mm'],p['mode'])
        key=f"{r['mode']}/{r['mm']:g}/{r['tag']}"
        assert key not in rows
        z=r['inputs']
        assert 0<z['G_W_K']<.1 and z['air_C']==70.
        data={k:z[k]for k in ('air_C','G_W_K','empty_K','theta','total_A','Vmean','Vrms','leak_W','reference_W')}
        rows[key]=dict(model=data,reference=r['file'],joint=r['temperature'][rev.b.LEAK]['fraction'],
                       separate=p['single_can_minimum'],checks=p['cases'])
    required={f'{m}/{h:g}/{t}'for m in rev.COOLING for h in grids for t in plan.TAGS}
    assert set(rows)==required
    data=dict(labels=fields.LOADS,order=list(plan.TAGS),groups=rows,grids=list(grids),cans=list(rev.model.CANS),
            ESR=d['esr_ohm'],lead=d['lead_K_W'],leakage_A=d['leakage_test_A'],reference_C=d['reference_C'],
            paths=q['paths'],forms=list(rev.b.FORMS),pilot=pilot,hardware_verified=False,release=False,
            sources={}if pilot else {p.name:sha(p)for p in [rev.OUT,side.OUT,Path(__file__),Path(fields.__file__)]})
    return 'window.reservoirInputs='+json.dumps(data,allow_nan=False,ensure_ascii=False,separators=(',',':'))+';\n'


if __name__=='__main__':
    if '--preview'in sys.argv:
        out=Path(sys.argv[sys.argv.index('--preview')+1]).resolve()
        assert out.name=='preview-cans.js'and E.parents[2]not in out.parents
        out.write_text(prepare((1.,)))
    else:
        data=prepare(rev.STEPS)
        if '--check'in sys.argv:assert data==OUT.read_text()
        else:OUT.write_text(data)
        print('reservoir_inputs.py',len(data),'characters')
