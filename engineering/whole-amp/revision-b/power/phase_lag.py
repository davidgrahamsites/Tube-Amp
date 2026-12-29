"""Check the 30 ms contact at the other three phase points. Do not reset the reserve."""
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
from itertools import product
import sys
import json
import contact_review as review
from contact_review import lag,E,read,sha,close,source

SPECS=tuple(f'{l}:{tag}:{phase}:30' for l,tag,phase in product((132,242),('bank','diode'),lag.PHASE))
PREPARE=lag.prepare
PATH=lag.path


def output(spec):
    return E/('pin-lag-'+spec.replace(':','-')+'.json')


def prepare(folder,spec):
    assert spec in SPECS
    old=spec[:-2]+'20'
    src,ref,names,meta=PREPARE(folder,old)
    file=PATH(old)
    z=read(file)
    assert all(z[k]==v for k,v in meta.items())
    a=z['attempts'][-1]
    when=a['indicated_s']
    seed=a['seed_V']
    close(a['guess_s'],when)
    close(when,meta['fault_s']+max(z['observed']['commands_s'].values())-z['fault_s'])
    d=lag.deck(src,meta,when,seed)
    assert source.bias.fixture_hash(d)==a['fixture']
    meta.update(initial_request_s=when,initial_V=seed,contact_ms=30,phase_parent=a['fixture'],
        scope='Keep the same 20 ms case at this phase as the control. Use its exact seed and request. Move only the primary contact from 20 to 30 ms after the request. No additional screen discharge or hardware decision.')
    meta['sources'][file.name]=sha(file)
    meta['sources'][Path(__file__).name]=sha(__file__)
    new=lag.deck(src,meta,when,seed)
    diff=[(v,w) for v,w in zip(d.splitlines(),new.splitlines(),strict=True) if v!=w]
    assert len(diff)==1 and all(v.startswith('Vpermit ') for v in diff[0])
    return src,ref,names,meta


@contextmanager
def paired():
    with patch.object(lag,'prepare',prepare),patch.object(lag,'path',output):
        yield


def study(folder):
    items=[]
    q=review.report(folder,True)
    assert read(E/'grid-contact.json')==q
    for spec in SPECS:
        with paired():r=review.control(folder,spec)
        base=q['contact'][spec[:-2]+'20']
        close(r['command_s'],base['command_s'])
        close(r['line_at_start_V'],base['line_at_start_V'],.001)
        close(r['reserve_V'],base['reserve_V'],.001)
        close(r['source_V'],base['source_V'],.001)
        assert len(read(output(spec))['attempts'])==1
        r.update(spec=spec,reference_W=base['plate_W'],change_W=r['plate_W']-base['plate_W'])
        items.append(r)
    assert len(items)==12
    return dict(release=False,hardware_verified=False,rows=items,samples=sum(v['samples'] for v in items),
        hashes={p.name:sha(p) for p in [Path(__file__),Path(lag.__file__),Path(review.__file__),E/'grid-contact.json']},
        scope='Twelve matched changes to 30 ms at the remaining phases. Include the four reference-phase cases from the contact comparison. No worst-phase, contact travel or physical release inference.')


if __name__=='__main__':
    folder=Path(sys.argv[1])
    if sys.argv[2] in ('--write','--check'):
        q=study(folder)
        path=E/'grid-angle.json'
        raw=json.dumps(q,allow_nan=False,indent=1)+'\n'
        if sys.argv[2]=='--write':path.write_text(raw)
        assert path.read_text()==raw
        print(len(q['rows']),q['samples'],max(v['plate_W'] for v in q['rows']))
    else:
        failed=[]
        for s in sys.argv[2:]:
            try:
                with paired():z=lag.solve(folder,s.rstrip('P'),s.endswith('P'))
                if isinstance(z,str):print(s,z)
                else:print(s,z['observed']['sockets']['a']['plate100_W']['mean'],flush=True)
            except (AssertionError,ValueError):
                import traceback
                traceback.print_exc()
                failed.append(s)
        if failed:raise SystemExit('Incomplete '+str(failed))
