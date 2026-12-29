"""Compare all 117 Power nets. Rebuild each affected branch, probe and signed port response."""
from film_source import *
from unittest.mock import patch
import numpy as np
import runpy
import power_paths as old
from power_paths import base as ref, analyze, load_board, finish, response, version
OUT=E/'paths.json'
TABLE=E/'paths.npz'
MATCH=old.MATCH
GROUND='GND'


def stamp():
    inspect()
    inputs=[old.OUT,old.TABLE,Path(old.__file__),Path(__file__),HERE/'film_source.py',
            PROJECT,PINS,OLD,MATCH,MATCH.with_name('work.py')]
    return dict(inputs={str(k.relative_to(L)):sha(k)for k in inputs},revision=version(),
        prior=sha(PRE),pcb_hash=sha(TARGET),**HOLD)


def compare():
    with patch.object(sys,'path',[str(MATCH.parent),*sys.path]):
        digest=runpy.run_path(str(MATCH))['digest']
    prior,current=map(load_board,(PRE,TARGET))
    assert prior.stackup==current.stackup and not current.warnings and not current.stackup.defaults_used
    assert len(current.edge.interiors)==17 and current.edge.exterior.equals(prior.edge.exterior)
    before,now=map(digest,(prior,current))
    assert before==read(old.OUT)['copper'] and set(before)==set(now) and len(now)==117
    updates=sorted(k for k in now if now[k]!=before[k])
    assert {GROUND,'B_PRE','B_EARLY','B_SCREEN','B_RECT','HV_MID_B','B_RAW',*ref.SERIES}<=set(updates)
    assert not set(updates).intersection({'BRK_OUT','U5_FEED_MID','U5_FILTERED_IN','CTRL_RAW'})
    return current,now,updates


def references():
    f,p,en,b=old.rows()
    saved=read(old.OUT)
    addition=read(ref.COPPER)
    f.update(saved['foil'])
    p.update({k:v for k,v in saved['ports'].items()if k!='enable'})
    b.update(saved['branches'])
    for k in ref.SERIES:
        f[k]=addition['foil'][k]
        p[k]=addition['ports'][k]
    return f,p,b


def build():
    start=stamp()
    old.validate()
    f,p,b=references()
    board,copper,names=compare()
    print('film_paths.py',len(names),'changed',names,flush=True)
    thin=finish(board)
    paths,branches,ports,arrays={},{},{},{}
    for net in sorted(set(names)-{GROUND},key=lambda k:(k not in b,k)):
        prior=f[net]
        assert prior['net']==net
        basis=None
        src,dst=prior['source'],prior['sink']
        if net in b:
            group=branches[net]=old.branch(board,thin,net,b[net])
            basis,=[v['reduced']['mohm']for v in group['paths']if (v['source'],v['sink'])==(src,dst)]
            print('film_paths.py',net,'worst',group['worst_mohm'],'of',group['budget_mohm'],group['within_copper_budget'],flush=True)
        assert (basis is not None)==prior['allocated']
        job=net,src,dst,net,prior['calculation_A'],prior['grid_mm'],basis,prior['method']
        rec=paths[net]=analyze('power',thin,job)
        assert rec['residual']<1.e-6 and not rec['warnings']
        if net in p:
            spec=p[net]
            ports[net],arrays[net]=response(thin,net,[spec['anchor'],*spec['sinks']],spec['grid_mm'])
        print('film_paths.py solved',len(paths),'of',len(names)-1,net,prior['mohm'],rec['mohm'],flush=True)
    assert start==stamp()
    np.savez_compressed(TABLE,**arrays)
    data=dict(**start,changed=names,copper=copper,foil=paths,branches=branches,ports=ports,table=sha(TABLE))
    OUT.write_text(json.dumps(data,sort_keys=True,allow_nan=False)+'\n')


def validate(deep=False):
    record=read(OUT)
    assert all(record[k]==v for k,v in stamp().items()) and sha(TABLE)==record['table']
    if deep:
        _,current,names=compare()
        assert current==record['copper'] and names==record['changed']
    f,p,b=references()
    changed=set(record['changed'])-{GROUND}
    assert set(record['foil'])==changed and set(record['branches'])==changed&b.keys()
    for k,q in record['branches'].items():
        assert q['worst_mohm']==max(r['reduced']['mohm']for r in q['paths'])
        assert all(q[t]==b[k][t]for t in ('amp','cell_mm','budget_mohm'))
        assert q['within_copper_budget']==(q['worst_mohm']<q['budget_mohm'])
    for k,q in record['foil'].items():
        assert all(q[v]==f[k][v]for v in ('net','source','sink','grid_mm','calculation_A','allocated','method'))
        assert not q['warnings'] and q['residual']<1.e-6
        assert abs(q['watts']-q['mohm']*.001*q['calculation_A']**2)<1.e-5*q['watts']
    with np.load(TABLE,allow_pickle=False)as data:
        assert set(data.files)==set(record['ports'])==changed&p.keys()
        for k,q in record['ports'].items():
            assert all(q[r]==p[k][r]for r in ('net','anchor','sinks','grid_mm','elements'))
            assert q['residual']<1.e-6
            mat=data[k]
            a=np.array(q['terminal_ohm'])
            expected=[a[i,i]if i==j else a[i,j]+a[j,i]for i,j in q['elements']]
            assert np.isfinite(mat).all()and mat.shape==(q['rows'],4+len(expected))
            np.testing.assert_allclose(mat[:,4:].sum(axis=0),expected,atol=1.e-9,rtol=3.e-5)
    return record


if __name__=='__main__':
    assert __debug__
    if '--check'not in sys.argv:build()
    q=validate('--check'in sys.argv)
    print('film_paths.py groups',len(q['branches']),'misses',[k for k,v in q['branches'].items()if not v['within_copper_budget']])
