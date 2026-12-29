"""Capture finer uninterrupted two-pulse models for winding protection analysis."""
from pathlib import Path
import argparse
import json
import numpy as np
from double_burst import case, single, END, SENSOR, detector, limits, sha, E


def trace(folder,line,step):
    assert step in (64,128,256,512,1024)
    deck,nodes,meta=case(folder,line,128)
    print('continuity.py',line,step,meta['fixture'],flush=True)
    time,w=single.p.rated.run_transient(deck,nodes,END,step,END)
    assert time[0]<1e-6 and abs(time[-1]-END)<1e-9
    assert np.all(np.diff(time)>0) and max(np.diff(time))<=1.0001/(1000*step)
    assert all(len(v)==len(time) and np.isfinite(v).all() for v in w.values())
    assert np.allclose(np.interp([.05,.15,.299,.35,.401,.699,.75,.801,1.099],time,w['envelope']),[0,1,1,2,1,1,2,1,1])
    assert max(abs(np.maximum(w['b_screen']-10,0)-78.4*w['fallback_ma']))<.001
    dst=folder/f'ht-{line}-{step}.npz'
    # Keep only the simulated current and phase reference in scratch storage.
    np.savez_compressed(dst,t=time,i=w['htct'],reference=w['heater']/12.)
    doc=dict(**{**meta,'steps':step},samples=len(time),latest_s=float(time[-1]),
        max_step_s=float(max(np.diff(time))),windows=limits(time,w),
        detector=detector(time,w),script_sha256=sha(Path(__file__)))
    dest=E/f'continuity-{line}-{step}.json'
    buf=json.dumps(doc,indent=1,allow_nan=False)+'\n'
    if dest.exists():
        assert dest.read_text()==buf
    else:
        dest.write_text(buf)
    print('continuous state saved',len(time),len(doc['detector']),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('line',type=int)
    p.add_argument('step',type=int)
    args=p.parse_args()
    trace(args.folder,args.line,args.step)
