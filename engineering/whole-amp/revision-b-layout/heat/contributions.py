"""Trace mean pad temperature to individual heat inputs at fixed boundary conditions."""
from pathlib import Path
import json
import sys
import numpy as np
from positions import E,read,positions,sha

ROOT=Path(__file__).parent
IDS=('272','325','102','453','272-quiet-64','272-half-64','325-drive-64','102-joint','102-esr','102-none')
INITIAL=('272','325','453','272-quiet-64')
LIMIT_K=5.e-6


def circuit_index():
    groups={}
    refs={}
    for v in positions().values():
        if v['kind']=='mount':continue
        k=v['ref']
        label=' '.join(v['circuit'].split())
        page,title=label.split(' ',1)
        key=v['board']+'-'+page
        group=groups.setdefault(key,dict(board=v['board'],sheet=page,title=title,refs=[]))
        assert group['title']==title and k not in refs
        group['refs'].append(k)
        refs[k]=key
    assert len(refs)==430 and len(groups)==50
    return dict(sorted(groups.items())),refs


def measured(matrix,watts,copper,observed):
    """Check a separate copper-only solution when one is available."""
    assert matrix.shape==(len(watts),len(watts))
    assert (watts>=0).all() and np.isfinite(matrix).all()
    assert matrix.min()>=-LIMIT_K
    terms=watts[:,None]*matrix
    residual=observed-terms.sum(axis=0)
    assert min(residual)>-LIMIT_K,min(residual)
    gap=None
    if copper is not None:
        gap=float(max(abs(copper-residual)))
        assert gap<LIMIT_K,gap
    return terms,residual,gap


def estimate(q,tags,names,table,h,chip,copper=None):
    assert q['mm']==table['grid_mm']==1 and q['condition']==table['case']
    assert not q['event'] and not q['release'] and not q['hardware_verified'] and not q.get('test_only')
    assert abs(q['conservation_error_W'])<1.e-6
    land=q['land_C']
    parts=q['parts']
    assert set(names)==set(parts)==set(land)
    load=np.array([parts[k]['W'] or 0. for k in names])
    retained=np.array([1. if r['heat_at']=='junction' else q['condition']['to_board'] for r in table['rows']])
    assert sorted(names[i] for i in np.where(retained==1.)[0])==sorted(chip)
    watts=load*retained
    assert abs(load.sum()-q['totals']['part_W'])<1.e-8
    assert abs(watts.sum()+q['totals']['copper_W']-q['totals']['to_nodes_W'])<1.e-8
    ambient=q['condition']['air']
    target=np.array([land[k]['mean_C']-ambient for k in names])
    matrix=np.column_stack([h,*[np.array([r['chip_K_W'][k] for r in table['rows']]) for k in chip]])
    readings=np.r_[target,[q['balance']['junction_C'][k]-ambient for k in chip]]
    contributions=watts[:,None]*matrix
    _,routes,gap=measured(h,watts,copper,target)
    other=readings-contributions.sum(axis=0)
    assert np.max(abs(routes-other[:len(names)]))<1.e-7 and min(other)>-LIMIT_K
    unknown=np.array([parts[k]['type']=='open' for k in names])
    assert unknown.sum()==53 and sum(parts[k]['type']=='copper' for k in parts)==1
    # Equal small additions to the open sources only. Use full deposition to test sensitivity.
    combined=matrix[unknown].sum(axis=0)
    extra=matrix[unknown].max(axis=0)
    leading=[names[i] for i in np.flatnonzero(unknown)[matrix[unknown].argmax(axis=0)]]
    rows={}
    for j,ref in enumerate([*names,*chip]):
        i=names.index(ref)
        total=float(readings[j])
        col=contributions[:,j]
        local=col[i]
        across=col[np.array(tags)!=tags[i]].sum()
        order=[a for a in (-col).argsort() if a!=i and col[a]>1.e-6]
        contributors=[(names[a],float(col[a])) for a in order[:4]]
        same=float(col.sum()-local-across)
        assert abs(total-(local+same+across+other[j]))<1.e-7
        key=ref if j<len(names) else ref+'@junction'
        rows[key]=dict(mean_C=ambient+total,self_K=float(local),same_board_K=same,
            other_board_K=float(across),copper_K=float(other[j]),other_sources=contributors,
            open_at_1mW_K=float(combined[j]*.001),open_peak=leading[j],open_peak_K_W=float(extra[j]))
    return dict(order=names,independent_error_K=gap,rise=rows)


def copper_only(problem,folder,case,q):
    from runs import get,sha_bytes
    s,f=get(folder,case)
    assert sha_bytes(s.bridge)==q['bridge_input'] and not f
    coeffs=problem.t.apply(s)[0]
    src=problem.t.matrix@coeffs
    assert abs(src.sum()-q['totals']['copper_W'])<1.e-8
    t,bal=problem.m.solve(src)
    assert abs(bal['out_W']-src.sum())<1.e-7
    return problem.p@t


def run(folder,initial=False):
    from runs import Problem,TRIALS
    fp=E/'thermal-responses.json'
    inputs=[fp,Path(__file__),E/'b1-positions.csv']
    groups,refs=circuit_index()
    table=read(fp)
    assert not table['hardware_verified'] and not table['release'] and not table.get('test_only')
    assert table['source_count']==len(table['rows'])==430 and table['reciprocal_error_K_W']<1.e-5
    tags,names=map(list,zip(*table['order']))
    assert names==[r['ref'] for r in table['rows']] and set(names)==set(refs)
    h=np.array([q['lands_K_W'] for q in table['rows']])
    chip=sorted(table['rows'][0]['chip_K_W'])
    problem=Problem(folder,1.,TRIALS['target'])
    assert names==problem.ids
    rows={}
    for arg in (INITIAL if initial else IDS):
        key='target-1-'+arg
        f=E/f'thermal-{key}.json'
        inputs.append(f)
        rec=read(f)
        assert rec['case']==arg
        copper=copper_only(problem,folder,arg,rec) if arg in ('272','102') else None
        part=estimate(rec,tags,names,table,h,chip,copper)
        rows[key]=part
        rise=part['rise']
        k=max(rise,key=lambda r:rise[r]['open_at_1mW_K'])
        p=max(rise,key=lambda r:rise[r]['other_board_K'])
        print('contributions.py',key,k,rise[k]['open_at_1mW_K'],p,rise[p]['other_board_K'],part['independent_error_K'],flush=True)
    out=dict(inputs={p.name:sha(p) for p in inputs},cases=rows,circuits=groups,initial=initial,release=False,hardware_verified=False)
    path=E/'thermal-sources.json'
    if initial and path.exists() and not read(path).get('initial'):raise RuntimeError('Full transfer result already exists')
    path.write_text(json.dumps(out,allow_nan=False,separators=(',',':'))+'\n')


def check():
    h=np.array([[3.,1.,2.],[1.,8.,1.],[2.,1.,12.]])
    power=np.array([.25,.3,.01])
    copper=np.array([.03,.02,.01])
    expected=np.array([1.10,2.68,.93])
    terms,r,e=measured(h,power,copper,expected)
    assert abs(terms[0,2]-.50)<1.e-9 and max(abs(r-copper))<1.e-9 and e<1.e-9
    for err in (.05,-.05):
        try:measured(h,power,copper,expected+err)
        except AssertionError:continue
        raise ValueError('Temperature mismatch escaped the check')
    groups,refs=circuit_index()
    print('contributions.py',len(groups),len(refs),refs['R22'],refs['NT630'],flush=True)


if __name__=='__main__':
    if sys.argv[1]=='--check':check()
    else:run(Path(sys.argv[1]),'--initial' in sys.argv)
