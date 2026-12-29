"""Replay the drive and pickup coupling model using the changed ground plane and the actual tie strip."""
import tempfile
from entry_grid import *
import returns
import numpy as np


def compare(a,b):
    if type(a)==dict:
        assert set(a)==set(b)
        for key in a:compare(a[key],b[key])
    elif type(a)==list:
        for x,y in zip(a,b,strict=True):compare(x,y)
    elif type(a)==float:
        assert np.isclose(a,b,atol=1.e-8,rtol=1.e-5),(a,b)
    else:assert a==b


def run(verify_only):
    proof=stamp()
    # Freeze the starting vector used by the multigrid hierarchy on this rerun.
    np.random.seed(1766990)
    f='reverb-transfer.json'
    with tempfile.TemporaryDirectory()as temp:
        with mapped(),patch.multiple(returns,E=Path(temp),actual=drawing,pcb=board):
            returns.main()
        new=read(Path(temp)/f)
    old=read(A/f)
    assert old['pcb_hash']==sha(PRE) and new['pcb_hash']==sha(BOARD)
    assert old['module_hash']==new['module_hash']
    assert len(old['cases'])==len(new['cases'])==4
    for k,v in new['cases'].items():
        assert all(q['residual']<1e-6 for q in v['rows'])
        assert not v['warnings'] and len(v['rows'])==len(old['cases'][k]['rows'])
        print('pickup.py',k,len(v['rows']),flush=True)
    new.update(solver_seed=1766990,source_proof=proof,previous=sha(A/f),code=sha(Path(__file__)),operation_authorized=False)
    if not verify_only:(E/f).write_text(json.dumps(new,indent=1,sort_keys=True,allow_nan=False)+'\n')
    compare(new,read(E/f))


if __name__=='__main__':
    assert __debug__
    run('--check'in sys.argv)
