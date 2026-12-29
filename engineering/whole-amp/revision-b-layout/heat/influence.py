"""Estimate the response to heat at each component location. No current or part rating implied."""
import json
from dataclasses import asdict
from pathlib import Path
import sys
import numpy as np
from scipy import sparse
from assembly import Model,Conditions
from mesh import E,TAGS,sha,dump,read

HERE=Path(__file__).parent
PITCH=8.


def pads(model):
    parts=[]
    ix=[]
    wt=[]
    for tag in TAGS:
        for ref,(k,w) in model.net.parts[tag].items():
            parts.append((tag,ref))
            ix.append(k)
            wt.append(w)
    assert len(parts)==len(set(k for tag,k in parts))==430
    counts=list(map(len,ix))
    return parts,sparse.csr_matrix((np.concatenate(wt),np.concatenate(ix),np.r_[0,np.cumsum(counts)]),
                          shape=(len(parts),model.net.size))


def simplified(b,t):
    # Return the local peak of each 8 mm square at full model resolution. The reader displays this as a patch.
    u=b.cells(t,0)
    ratio=round(PITCH/b.h)
    ny,nx=u.shape
    v=np.pad(np.nan_to_num(u,nan=-1.),[(0,(-ny)%ratio),(0,(-nx)%ratio)],constant_values=-1.)
    v=v.reshape(v.shape[0]//ratio,ratio,v.shape[1]//ratio,ratio).max(axis=(1,3))
    iy,ix=np.unravel_index(np.nanargmax(u),u.shape)
    return dict(max_K_W=float(u[iy,ix]),xy_mm=[float((ix+.5)*b.h),float((iy+.5)*b.h)],
              patch_shape=v.shape,patch_K_W=np.around(v.ravel(),5).tolist())


def deposit(m,tag,ref):
    p=np.zeros(m.net.size)
    if tag=='power' and ref in m.chips:
        p[m.chips[ref]]=1.
    else:
        i,w=m.net.parts[tag][ref]
        p[i]=w
    return p


def check(m,tag,ref,measure):
    p=deposit(m,tag,ref)
    t,budget=m.solve(p)
    assert abs(1-budget['out_W'])<1.e-7
    board={k:simplified(b,t) for k,b in m.net.boards.items()}
    response=measure@t
    return dict(tag=tag,ref=ref,heat_at='junction' if ref in m.chips else 'lands',
         board=board,lands_K_W=np.round(response,7).tolist(),sink_K_W={k:float(t[i]) for k,i in m.sinks.items()},
         chip_K_W={k:float(t[i]) for k,i in m.chips.items()},residual=budget['max_residual_W'],
         balance_W=budget['error_W'])


def solve(folder):
    path=folder/'influence'
    path.mkdir(exist_ok=True)
    m=Model(folder,1.,Conditions())
    names,measurement=pads(m)
    files=[HERE/f for f in ['mesh.py','solid.py','exchange.py','assembly.py','influence.py']]
    files.extend([E/'fit.json',E/'thermal-stack.json',E/'regulator-heat.json'])
    keys={p.name:sha(p) for p in files}
    rows=[]
    for j,(tag,ref) in enumerate(names):
        f=path/(tag+'-'+ref+'.json')
        cached=read(f) if f.exists() else {}
        if cached.get('inputs')!=keys:
            cached=dict(inputs=keys,result=check(m,tag,ref,measurement))
            dump(f,cached)
        r=cached['result']
        rows.append(r)
        if j<3 or j%10==9:
            print('influence.py',j+1,tag,ref,r['board'][tag]['max_K_W'],flush=True)
    # Compare transferable heat at the actual source node, including each regulator junction.
    v=np.array([q['lands_K_W'] for q in rows])
    for i,(tag,k) in enumerate(names):
        if k in m.chips:v[:,i]=[q['chip_K_W'][k] for q in rows]
    reciprocal=float(np.max(abs(v-v.T)))
    print('responses',len(rows),'reciprocity error K/W',reciprocal,flush=True)
    assert reciprocal<1.e-5,reciprocal
    assert keys=={p.name:sha(p) for p in files}
    out=dict(inputs=keys,case=asdict(m.options),source_count=len(rows),grid_mm=1,patch_mm=PITCH,order=names,
        reciprocal_error_K_W=reciprocal,rows=rows,hardware_verified=False,release=False)
    (E/'thermal-responses.json').write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':solve(Path(sys.argv[1]))
