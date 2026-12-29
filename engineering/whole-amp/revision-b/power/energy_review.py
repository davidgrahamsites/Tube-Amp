"""Audit the four warm endpoints and the independent passive energy calculations."""
from pathlib import Path
import json
import sys
import passive_store as p
from passive_store import E,read,sha,close


def record(folder,spec):
    q,diode,meta=p.inputs(folder,spec)
    f=p.location(spec)
    a=read(f)
    assert all(a[k]==v for k,v in meta.items())
    source=read(E/'grid-contact.json')['added_screen'][spec]
    close(source['dump_B_J'],a['dump_B_to_endpoint_J'])
    close(source['storage_V'],q['voltage_V']['b_main'])
    assert source['shift_deg']==0 and source['step_us']==17.5
    rows=a['rows']
    assert [(v['group'],v['return_on'],v['max_step_s']) for v in rows]==[
        (g,b,s) for g,b in p.CASES for s in p.STEPS]
    pairs=[]
    for i,(g,b) in enumerate(p.CASES):
        src,rb,stored=p.circuit(q,diode,g,b)
        total=sum(stored.values())
        bound=total*p.DUMPS[1]/sum(p.DUMPS)
        coarse,fine=rows[2*i:2*i+2]
        for v in (coarse,fine):
            assert v['deck']==p.drain.sha256(src.encode()).hexdigest()
            assert v['stored_J']==stored and v['total_J']==total
            assert v['samples']>=p.drain.END/v['max_step_s']
            assert 0<v['first_under_5mA_s']<p.drain.END
            assert 0<v['bank_at_12s_V']<v['bank_at_4s_V']<q['voltage_V']['b_main']
            assert 0<v['pre_at_12s_V']<q['voltage_V']['b_pre']
            assert 0<v['final_J']<total and min(v['losses_J'].values())>=0
            residual=total-v['final_J']-sum(v['losses_J'].values())
            assert residual==v['balance_J'] and abs(residual)<1.e-6
            amps2=v['losses_J']['dump']/(sum(p.DUMPS)+.1)
            for x,r in zip(v['dump_J'],p.DUMPS,strict=True):
                close(x,r*amps2,1.e-8)
            assert 0<sum(v['feed_J'])<=v['losses_J']['feeds']
            assert 0<v['dump_J'][1]<bound
        diff=abs(coarse['dump_J'][1]-fine['dump_J'][1])
        assert diff<1.e-5
        pairs.append(dict(group=g,return_ohm=rb,stored_J=total,delta_J=diff,
            later_B_J=fine['dump_J'][1],combined_B_J=fine['dump_J'][1]+source['dump_B_J'],
            conditional_B_J=bound+source['dump_B_J'],bank_at_4s_V=fine['bank_at_4s_V'],
            pre_at_12s_V=fine['pre_at_12s_V'],first_under_5mA_s=fine['first_under_5mA_s']))
    return dict(spec=spec,line_V=a['line_V'],fault=a['fault'],file=f.name,sha256=sha(f),
        probes=p.points.path(spec).name,probe_sha256=sha(p.points.path(spec)),
        source_B_J=source['dump_B_J'],main_V=source['storage_V'],choke_A=q['choke_A'],
        samples=sum(v['samples'] for v in rows),runs=len(rows),pairs=pairs,
        max_residual_J=max(abs(v['balance_J']) for v in rows))


def report(folder):
    rows=[record(folder,k) for k in p.points.SPECS]
    assert len(rows)==4
    cases=[v for a in rows for v in a['pairs']]
    assert len(cases)==16
    peak={key:max(v[key] for v in cases) for key in ('stored_J','delta_J','later_B_J',
        'combined_B_J','conditional_B_J','bank_at_4s_V','pre_at_12s_V','first_under_5mA_s')}
    older=read(E/'screen-drain.json')
    ref=max(r['dump_J'] for r in older['rows'])
    assert len(older['rows'])==80 and round(ref,2)==p.MAXIMUM
    assert peak['combined_B_J']<peak['conditional_B_J']<ref
    deps=[Path(__file__),Path(p.__file__),Path(p.points.__file__),Path(p.drain.__file__),
        E/'grid-tails.json',E/'screen-drain.json',E/'grid-contact.json']
    return dict(release=False,hardware_verified=False,rows=rows,
        runs=sum(r['runs'] for r in rows),samples=sum(r['samples'] for r in rows),
        fine_max=peak,earliest_s=min(v['first_under_5mA_s'] for v in cases),
        residual_J=max(r['max_residual_J'] for r in rows),independent_stress_J=ref,
        hashes={p.name:sha(p) for p in deps},
        scope='Add only the earlier second resistor energy to the passive estimate. The conditional limit partitions just the listed stored energy through the two series resistors with no new source. Neither estimate proves actual device stress, SCR release, safe voltage or restart timing.')


if __name__=='__main__':
    assert __debug__ and sys.argv[2] in ('--write','--check')
    z=report(Path(sys.argv[1]))
    f=E/'grid-storage.json'
    raw=json.dumps(z,allow_nan=False,indent=1)+'\n'
    if sys.argv[2]=='--write':f.write_text(raw)
    assert f.read_text()==raw
    print(z['runs'],z['samples'],z['fine_max'],z['earliest_s'],z['residual_J'])
