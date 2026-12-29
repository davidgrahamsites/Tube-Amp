"""Measure the return as a Norton source at MIX_OUT. Verify with independent terminations."""
from pathlib import Path
from hashlib import sha256
import numpy as np
import json
import sys
import postamp as p
ac=p.ac


def split(d):
    a=d.index('C601 FX_RETURN ')
    b=d.index('RPA OT_PA ')
    c=d.index('Vdry test_in ')
    assert a<b<c
    out=d[:a]+d[b:c]+'Idry 0 MIX_OUT DC 0 AC 1\n.end\n'
    options=next(x for x in d.splitlines() if x.startswith('.options method=gear'))
    drive='Return and recovery to MIX_OUT\n'+options+'\n'+d[a:b]+d[c:]
    assert out.count('MIX_OUT')==3 and 'C19 MIX_OUT' in out and 'R24 MIX_OUT' in out
    assert 'R618 WET_AC MIX_OUT' in drive and 'R612 FX_RETURN MIX_OUT' in drive
    return out,drive


def run(d,nodes,branches,ppd):
    ac.SP.logs.clear()
    try:
        f,t,dc=ac.run_ac(d,nodes,branches,f'dec {ppd} .1 10000000')
        assert all(np.isfinite(y).all() for y in t.values()) and len(f)==ppd*8+1
        return f,t,dc
    except Exception:
        print(ac.SP.logs[-20:],flush=True)
        raise
    finally:
        ac.SP.cmd('remcirc')


def solve(d,ppd=120):
    nodes=('mix_out','fx_return','out_buf','eqmid','signal','eq2_out','port','tanksrc')
    items=[]
    for k in range(2):
        u=ac.change(d,'Vdry test_in 0 DC 0 AC 1',f'Vdry test_in 0 DC 0 AC {1-k}')
        f,t,dc=run(ac.append_elements(u,[f'Vreturn mix_out 0 DC 0 AC {k}']),nodes,['vreturn'],ppd)
        items.append(t)
        print('clamp',k,dc,flush=True)
        assert abs(dc['eqmid']-7.5)<.02 and abs(dc['out_buf'])<.02
    current=items[0]['vreturn']
    y=-items[1]['vreturn']
    assert np.min(y.real)>0
    checks=[]
    for r,c in ((1e7,0),(1.e5,22.e-9),(47000,2.2e-9)):
        t1,x,o=run(ac.append_elements(d,[f'Rprobe_term mix_out 0 {r}',f'Cprobe_term mix_out 0 {max(c,1e-18)}']),nodes,(),ppd)
        assert np.array_equal(t1,f)
        predicted=current/(y+1/r+2j*np.pi*f*max(c,1e-18))
        effect=items[0]['fx_return']+items[1]['fx_return']*predicted
        err=float(max(abs(x['mix_out']-predicted)/np.maximum(.0001,abs(predicted))))
        errfx=float(max(abs(x['fx_return']-effect)/np.maximum(.0001,abs(effect))))
        print(r,c,err,errfx,flush=True)
        checks.append(dict(ohm=r,farad=c,mix_error=err,fx_error=errfx,mix_dc_V=o['mix_out']))
        assert max(err,errfx)<1.e-4
    return f,y,current,items[0]['fx_return'],items[1]['fx_return'],dict(dc=dc,checks=checks)


def equivalent(folder,d,ppd=120):
    sig=sha256((p.fixture_hash(d)+str(ppd)+sha256(Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()
    path=folder/f'bridge-{sig[:18]}.npz'
    if not path.exists():
        f,y,i,v,u,record=solve(d,ppd)
        with path.with_suffix('.part').open('wb') as out:
            np.savez(out,f=f,y=y,i=i,v=v,u=u,key=sig,record=json.dumps(record))
        path.with_suffix('.part').replace(path)
    with np.load(path,allow_pickle=False) as data:
        assert str(data['key'])==sig
        return tuple(data[k] for k in ('f','y','i','v','u'))+(dict(json.loads(str(data['record'])),key=sig),)


if __name__=='__main__':
    folder=Path(sys.argv[1])
    d,c=p.source(folder,p.sample(folder))
    amp,drive=split(d)
    f,y,i,v,u,r=equivalent(folder,drive)
    print('Norton',r['key'],np.min(y.real),np.max(y.real))
