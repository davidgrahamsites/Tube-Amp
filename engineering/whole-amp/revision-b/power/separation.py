"""Move only the second overload in the warm model. Record both pulses and recovery."""
from pathlib import Path
import sys
import numpy as np
import json
from double_burst import case,single,sha


def solve(folder,line,period_ms,step):
    assert line in (132,220,242) and period_ms in (400,600,800,1200,4000) and step in (128,256,512)
    start=.300+period_ms/1000
    end=start+.400
    deck,nodes,base=case(folder,line,128)
    original=single.p.rated.one_line(deck,'Vdrive_env ')
    tail=' .7 1 .70004 2 .8 2 .80004 1)'
    assert original.endswith(tail)
    new=original[:-len(tail)]+f' {start:.5f} 1 {start+.00004:.5f} 2 {start+.1:.5f} 2 {start+.10004:.5f} 1)'
    altered=single.p.parallel.change(deck,original,new)
    assert altered.replace(new,original)==deck
    print('separation.py',line,period_ms,step,single.p.fixture_hash(altered),flush=True)
    t,w=single.p.rated.run_transient(altered,nodes,end,step,end)
    assert t[0]<1.e-6 and abs(t[-1]-end)<1.e-9 and np.all(np.diff(t)>0)
    assert max(np.diff(t))<=1.0001/(1000*step) and all(np.isfinite(v).all() for v in w.values())
    x=[.05,.15,.299,.35,.401,start-.001,start+.05,start+.101,end-.001]
    assert np.allclose(np.interp(x,t,w['envelope']),[0,1,1,2,1,1,2,1,1])
    assert max(abs(np.maximum(w['b_screen']-10,0)-78.4*w['fallback_ma']))<.001
    dest=folder/f'gap-{line}-{period_ms}-{step}'
    np.savez_compressed(dest.with_suffix('.npz'),t=t,i=w['htct'],reference=w['heater']/12)
    result=dict(parent=base['fixture'],fixture=single.p.fixture_hash(altered),steps=step,
       onset_s=[.3,start],end_s=end,line_V=line,hz=base['hz'],samples=len(t),
       envelope_source=sha(Path(__file__)),hardware_verified=False,release=False)
    dest.with_suffix('.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print('completed separation',line,period_ms,step,len(t),flush=True)


if __name__=='__main__':
    solve(Path(sys.argv[1]),*map(int,sys.argv[2:]))
