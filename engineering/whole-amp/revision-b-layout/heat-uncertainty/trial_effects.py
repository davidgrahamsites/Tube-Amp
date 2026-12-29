"""Evaluate the saved loss examples one at a time. Preserve their source and grid identities."""
from pathlib import Path
import sys,json
import numpy as np
import response_open as src
from response_open import read,sha,E,OUTPUT,HERE,HOLD
OUT=E/'response-trials.json'


def apply(source,data,transfer):
    assert not source['simultaneous_operation'] and len(source['trials'])==38
    assert set(data['ports'])==set(source['ports']) and data['air_C']==70.
    names=data['outputs']
    assert len(set(names[:-4]))==len(names)-4 and set(names[-4:])=={'U4','U5','U6','U7'}
    names=names[:-4]+[k+' junction'for k in names[-4:]]
    base=np.array(data['initial_C'])
    assert transfer.shape==(56,len(names)) and np.isfinite(base).all()
    totals=[]
    for trial in source['trials']:
        power=np.array([trial['watts'].get(k,0.) for k in data['ports']])
        assert abs(power.sum()-trial['total_W'])<1.e-12 and power.min()>=0.
        increment=power@transfer
        row=int(increment.argmax())
        chips=int(increment[-4:].argmax())+len(names)-4
        check=sum(trial['watts'][k]*transfer[data['ports'].index(k),row]for k in trial['watts'])
        assert abs(check-increment[row])<1.e-12
        largest=int(np.argmax(power*transfer[:,row]))
        values=dict(tag=trial['name'],kind=trial['kind'],total_W=trial['total_W'],high=names[row],
            rise_K=float(increment[row]),base_C=float(base[row]),added_C=float(base[row]+increment[row]),
            driver=data['ports'][largest],contribution_K=float(power[largest]*transfer[largest,row]),
            chip=names[chips],chip_rise_K=float(increment[chips]),chip_base_C=float(base[chips]))
        totals.append(values)
    assert {r['kind']for r in totals}=={'bridge','ripple','edge','wet','park'}
    units={}
    for j,k in enumerate(data['ports']):
        i=names.index(k)
        gain=transfer[j,i]
        assert gain>0
        units[k]=dict(board=source['ports'][k]['board'],initial_C=float(base[i]),
            direct_K_W=float(gain),additional_mW_per_K=float(1000./gain),
            peak_K_W=data['columns'][j]['peak_K_W'],
            hottest_chip=names[transfer[j,-4:].argmax()+len(names)-4],
            chip_K_W=float(max(transfer[j,-4:])))
    return dict(trials=totals,units=units,direct_error_K=max(v['max_error_K']for v in data['controls']),
        balance_error_W=max(abs(v['balance_W'])for v in data['columns']))


def group(source,mode,h):
    p=E/f'response-{mode}-{h:g}.json'
    doc=read(p)
    assert doc['board']==source['boards']and not any(doc[k]for k in HOLD)
    assert doc['source'][OUTPUT.name]==sha(OUTPUT)
    assert doc['matrix_hash']==sha(p.with_suffix('.npz'))
    assert doc['source']['response_open.py']==sha(Path(src.__file__))
    d=doc['details']
    with np.load(p.with_suffix('.npz'),allow_pickle=False)as f:
        matrix=f['K_W']
    assert src.verify(matrix,d,d['common'])==doc['max_reciprocity_K_W']
    v=apply(source,d,matrix)
    record=dict(mode=mode,step_mm=h,receipt=sha(p),file=p.name,**v)
    top=max(record['trials'],key=lambda t:t['rise_K'])
    print('trial_effects.py',mode,h,len(record['trials']),top['tag'],top['high'],top['rise_K'],
        top['driver'],top['contribution_K'],record['direct_error_K'],flush=True)
    return record


def compare(grids):
    out={}
    for mode in ('target','shielded'):
        a,b=sorted([v for v in grids if v['mode']==mode],key=lambda q:q['step_mm'])
        assert (a['step_mm'],b['step_mm'])==(.5,1.)
        diff=[]
        for v,z in zip(a['trials'],b['trials'],strict=True):
            assert (v['tag'],v['total_W'])==(z['tag'],z['total_W'])
            diff.append((abs(v['rise_K']-z['rise_K']),v['tag']))
        worst,k=max(diff)
        sensitive=max(a['units'],key=lambda name:a['units'][name]['direct_K_W'])
        out[mode]=dict(peak_grid_change_K=worst,trial=k,most_sensitive=sensitive,
            additional_mW_per_K=a['units'][sensitive]['additional_mW_per_K'])
    return out


if __name__=='__main__':
    assert __debug__
    seed=read(OUTPUT)
    shapes=src.SHAPES[:3]if '--sample'in sys.argv else src.SHAPES
    cases=[group(seed,mode,h)for mode,h in shapes]
    if len(cases)==4:
        result=dict(boards=seed['boards'],source=sha(OUTPUT),tool=sha(Path(__file__)),
            cases=cases,compare=compare(cases),responses=224,runs=152,**HOLD)
        text=src.encode(result)+'\n'
        if '--check'not in sys.argv:OUT.write_text(text)
        assert text==OUT.read_text()
        print('trial_effects.py',result['compare'],flush=True)
