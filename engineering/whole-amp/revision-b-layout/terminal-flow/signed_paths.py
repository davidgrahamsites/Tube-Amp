"""Reduce replayed current products on the installed Main copper. Never start a simulator."""
from pathlib import Path
import json,sys
import numpy as np
import moments as replay
import v3_contacts as cm
from moments import L,HERE,sha,read,HOLD
E=HERE/'evidence'
W=L/'vent-current/wider'
P=L/'installed-heat/evidence'
NATIVE=L/'mated-review/main/Main_B.kicad_pcb'
TUBE=L.parent/'simulation/models/dm12ax7s.inc'
UPDATED=P/'main-paths.npz'
FIELDS=W/'physical-ports.npz'


def verify():
    prior=read(W/'thermal-inputs.json')
    phys=read(W/'physical-ports.json')
    old=read(W/'copper.json')
    current=read(P/'main-paths.json')
    geo=read(P/'main-geometry.json')
    assert all(sha(L/k)==v for k,v in current['inputs'].items())
    assert current['pcb_hash']==geo['pcb_hash']==sha(NATIVE)
    assert phys['pcb_hash']==old['pcb_hash']==current['prior']==prior['pcb_hash']
    assert phys['revision']==current['revision']==prior['revision']
    assert phys['basis_file_hash']==sha(FIELDS)==prior['products'][FIELDS.name]
    assert not any(current[k] or geo[k] for k in HOLD)
    fresh=current['matrices']['physical-ports']
    assert current['table']==sha(UPDATED)
    assert set(fresh)==set(current['changed'])&set(phys['groups'])
    groups={**phys['groups'],**fresh}
    assert set(groups)-set(cm.SINKS)=={'COIL_CH'}
    for n in cm.SINKS:
        assert (n not in fresh)==(current['copper'][n]==old['copper']['trial'][n])
        pins={ref+'.'+p for ref,x in geo['parts'].items()for p,net,*_ in x['pads']if net==n}
        assert pins=={groups[n]['anchor'],*groups[n]['sinks']}
    return groups,set(fresh)


def reduce(folder,name,branch,groups,fresh):
    root=folder/'board/terminal'/branch
    file=root/(name+'.json')
    arc=root/(name+'.npz')
    deck,_,_,prior,expected=replay.circuit(folder,name)
    meta=read(file)
    assert all(meta[k]==v for k,v in expected.items())
    assert meta['moments_hash']==sha(arc)
    keys=expected['cards']
    err=meta['errors']
    with np.load(arc,allow_pickle=False)as items:
        g,a=items['gram'],items['avg']
    check=replay.compare(g,a,err['samples'],err['output_W'],prior,keys)
    assert check==err
    accepted=max(err['peak_rms_A'],err['peak_mean_A'])<1.e-7 and err['drift_W']<1.e-5
    out=dict(case=name,cache_branch=branch or 'primary',errors=err,accepted=accepted,
         archive=expected['archive'],fixture=expected['fixture'],end_s=expected['end_s'],
         interval_s=expected['span_s'],cards=len(keys),moments=sha(arc),metadata=sha(file))
    if not accepted:return out
    cm.forms(prior['cards'],deck,NATIVE.read_text(),TUBE)
    results={}
    with np.load(FIELDS,allow_pickle=False)as f,np.load(UPDATED,allow_pickle=False)as z:
        for k in cm.SINKS:
            data=z['physical-ports/'+k] if k in fresh else f[k]
            results[k]=cm.evaluate(k,groups[k],data,keys,g,a)
            results[k]['basis']='mated' if k in fresh else 'unchanged'
    out['paths']=results
    out['unmapped']=['COIL_CH']
    probe=cm.vector(keys,'CTmid')
    out['probe_A']=float(np.sqrt(probe@g@probe))
    return out


def run(folder,name,branch,check):
    groups,fresh=verify()
    summary=reduce(folder,name,branch,groups,fresh)
    files=[NATIVE,TUBE,W/'thermal-inputs.json',W/'physical-ports.json',W/'copper.json',
           P/'main-geometry.json',P/'main-paths.json',Path(cm.__file__),Path(replay.__file__),
           Path(__file__),L/'current/ports.py',L/'current/adapter.py']
    obj=dict(**summary,**HOLD,inputs={str(p.relative_to(L.parent)):sha(p)for p in files},
        basis=sha(FIELDS),revised=sha(UPDATED),foil_C=80,wall_um=15,copper=read(P/'main-paths.json')['pcb_hash'],
        loopviz=read(W/'physical-ports.json')['revision'])
    dest=E/((branch+'-'if branch else '')+name+'.json')
    s=json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n'
    if check:assert dest.read_text()==s
    else:dest.write_text(s)
    print(dest.name,obj['accepted'],len(summary.get('paths',{})))
    for key,v in summary.get('paths',{}).items():
        print(key,round(v['into_board_rms_A']*1.e6,5),'uA',round(v['foil_W']*1.e9,8),'nW')


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]),sys.argv[2],'arm64'if '--arm64'in sys.argv else '','--check'in sys.argv)
