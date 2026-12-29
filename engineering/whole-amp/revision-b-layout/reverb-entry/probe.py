"""Rebuild exactly those fixed pair probes whose copper has changed on Reverb."""
from entry import *
sys.path[:0]=[str(L/'spread/factory'),str(L/'mating/factory'),str(L/'current')]
from spread_transfer import digest,foil_row,update
from adapter import finish,load_board,version
from ports import response,CIRCUITS
from foil import analyze
A=L/'evidence'


def match():
    a,b=map(load_board,[PRE,ROOT/NAME])
    assert not b.warnings and not b.stackup.defaults_used
    base,new=map(digest,[a,b])
    assert 57==len(base)==len(new) and set(base)==set(new)
    change=sorted(k for k in base if base[k]!=new[k])
    assert change==['GND','IN_AC','PA_RETURN_TO_MIX']
    return b,new,change


def study(test):
    import numpy as np
    a=A/'reverb-foil.json'
    p=E/'project.json'
    base=read(a)
    assert sha(PRE)==base['pcb_hash']and sha(ROOT/NAME)==read(p)['readback']['board_hash']
    assert version()==base['revision']and base['copper']=='reduced'
    b,new,change=match()
    groups={}
    for k in change:
        r=base['groups'][k]
        assert r['net']==k and not r['allocated'] and r['calculation_A']==.01
        task=(k,r['source'],r['sink'],k,.01,r['grid_mm'],None,r['method'])
        print('probe.py',task,flush=True)
        result=groups[k]=analyze('reverb',finish(b),task)
        assert not result['warnings']and result['residual']<1e-6
        print('probe.py',k,r['mohm'],result['mohm'],result['residual'],flush=True)
    record=dict(base=sha(a),project=sha(p),pcb_hash=sha(ROOT/NAME),probes=sha(Path(__file__)),copper=new,
        revision=version(),groups=groups,**HOLD)
    out=E/'probes.json'
    if not test:
        out.write_text(json.dumps(record,sort_keys=True,allow_nan=False)+'\n')
    else:
        saved=read(out)
        ref=saved.pop('groups')
        assert saved=={k:v for k,v in record.items()if k!='groups'} and sorted(ref)==change
        def compare(a,b):
            if type(a)==dict:
                assert set(a)==set(b)
                for key in a:compare(a[key],b[key])
            elif type(a)==list:
                for x,y in zip(a,b,strict=True):compare(x,y)
            elif type(a)==float:
                assert np.isclose(a,b,rtol=2.e-6,atol=1.e-10),(a,b)
            else:assert a==b
        compare(ref,groups)


if __name__=='__main__':
    assert __debug__
    study('--check'in sys.argv)
