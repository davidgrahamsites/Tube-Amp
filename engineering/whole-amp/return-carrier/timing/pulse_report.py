"""Check per-cycle limits against the matching averaged and pulsed T05-C records."""
from pathlib import Path
import sys,json
import numpy as np
import switched as sw
from common import read,sha,HERE

E=HERE/'evidence'
GROUPS={
 'fixed':('fixed:heavier:1:376:10','fixed:lighter:2:424:10'),
 'drawn':('drawn:masked:1:376:10','drawn:bare:2:424:10'),
 'separate':('highload:heavier:1:376:10','highload:heavier:2:424:10',
             'lowload:lighter:1:376:10','lowload:lighter:2:424:10')}


def result(work,spec):
    selection,model,member,khz,ns=spec.split(':')
    sw.run(work,spec,True)
    name=spec.replace(':','-')
    file=work/'board-pulses'/('result-'+name+'.json')
    data=read(file)
    ref=data['reference']
    pulse=data['pulse']
    lo,hi=ref['limits']
    test=pulse['meta']
    assert test['source_trace']==ref['trace'] and test['cycles']==18
    assert not any(data[k] or ref[k] for k in ['release','hardware_verified','operation_authorized'])
    assert (int(khz),int(ns))==(test['khz'],test['ns']) and abs(test['area_error_V'])<1.e-9
    rows={}
    for method,r in [('average',data['average']),('switching',pulse['reading'])]:
        assert r['start_cycle']==14 and r['end_cycle']==18 and r['worst_cycle_balance_W']<.00015
        levels=r['levels_Vpk']
        assert len(levels)==5 and all(np.isfinite(levels))
        margin=[min(v-lo,hi-v)for v in levels]
        rows[method]=dict(levels_Vpk=levels,five_cycle_Vpk=r['level_Vpk'],margin_V=margin,
            worst_V=min(margin),cycle=14+margin.index(min(margin)),balance_W=r['worst_cycle_balance_W'])
    h=rows['switching']
    assert data['worst_cycle']==h['cycle'] and data['margin_V']==h['worst_V']
    p=ref['pcb']
    return dict(selection=selection,model=model,case=int(member),khz=int(khz),step_ns=int(ns),edge_ns=test['edge_ns'],
        limits_Vpk=[lo,hi],banks_pF=[p['Cf_bank_pF'],p['Cg_bank_pF']],level_change_V=h['levels_Vpk'][-1]-rows['average']['levels_Vpk'][-1],
        result_sha=sha(file),fixture=ref['fixture'],trace=test['sha'],**rows)


def report(work,group):
    specs=GROUPS[group]
    rows=[result(work,x)for x in specs]
    assert len({r['fixture']for r in rows})==len(rows)
    for a,b in zip(rows[::2],rows[1::2]):
        assert a['banks_pF']==b['banks_pF'] and (a['case'],b['case'])==(1,2)
    checks={m:sum(r[m]['worst_V']>=0 for r in rows)for m in ('average','switching')}
    files=[Path(__file__),Path(sw.__file__),E/'centers.json',E/'fields.json']
    files.extend(E/(s+'-banks.json') for s in sorted({x['selection']for x in rows}-{'fixed'}))
    return dict(group=group,checked_cycle_range=[14,18],scenarios=rows,passed=checks,
        sources={p.name:sha(p)for p in files},release=False,operation_authorized=False,hardware_verified=False,
        model='Open-loop command replay with a switched bridge. Each pair shares the same physical capacitors.')


if __name__=='__main__':
    assert __debug__
    for name in [a for a in sys.argv[2:] if a!='--check']:
        d=report(Path(sys.argv[1]),name)
        file=E/('pulse-'+name+'.json')
        if '--check' not in sys.argv:file.write_text(json.dumps(d,indent=1,allow_nan=False)+'\n')
        assert d==read(file)
        print(file.name,d['passed'],[round(r['switching']['worst_V'],6)for r in d['scenarios']])
