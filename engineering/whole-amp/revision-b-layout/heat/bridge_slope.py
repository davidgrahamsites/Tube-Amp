"""Find the positive-feedback threshold of a common local leakage slope in the four-tab model."""
from pathlib import Path
import sys
import numpy as np
import bridge_mean as model
from mesh import E,dump,sha,read

OUT=E/'bridge-slope.json'


def threshold(temperature,reverse):
    assert np.all(reverse>0) and np.all(temperature>0)
    T=.5*(temperature+temperature.T)
    assert np.max(abs(T-temperature))<1.e-5
    # Scale by the square root of reverse voltage to form a symmetric similar matrix.
    M=T[None,:,:]*reverse[:,None,:]
    v=np.sqrt(reverse)
    symmetric=T[None,:,:]*v[:,:,None]*v[:,None,:]
    rho=np.linalg.eigvalsh(symmetric)[:,-1]
    check=np.linalg.eigvals(M)
    assert max(abs(check.imag.ravel()))<1.e-7
    err=np.max(abs(check.real.max(axis=1)-rho))
    assert err<1.e-7
    rows=M.sum(axis=-1)
    assert np.all(rows.min(axis=1)<=rho+1.e-9) and np.all(rows.max(axis=1)>=rho-1.e-9)
    i=int(np.argmax(rho))
    rate=1./rho[i]
    assert abs(max(abs(np.linalg.eigvals(rate*M[i])))-1)<1.e-10
    return dict(index=i,common_A_K=float(rate),spectral_K_A=float(rho[i]),
      row_bound_A_K=float(1./rows.max()),independent_error_K_A=float(err),
      reverse_V=reverse[i].tolist(),K_A=M[i].tolist(),cases=len(reverse))


def run(check):
    src=E/'bridge-reverse.json'
    raw=read(src)
    x=np.array([[r['diodes'][k]['average_reverse_V']for k in model.D] for r in raw['cases']])
    assert x.shape==(464,4)
    assert np.max(abs(x-model.data()[2]))<1.e-12
    deps=[src,Path(__file__),Path(model.__file__)]
    outputs={}
    for name in model.FULL:
        f=E/('bridge-mean-'+name.replace(':','-')+'.json')
        model.check(name)
        d=read(f)
        deps.append(f)
        m=np.asarray(d['theta_K_W'])+np.eye(4)*model.RJC
        q=threshold(m,x)
        assert q['cases']==d['cases']
        outputs[name]=q
    trial=threshold(np.array([[10.,1.],[1.,10.]]),np.array([[2.,2.],[1.,1.]]))
    assert abs(trial['common_A_K']-1/22)<1.e-12
    out=dict(diodes=model.D,inputs={p.name:sha(p)for p in deps},models=outputs,synthetic=trial,
        method='Hold reverse voltage and other power fixed. Use a common small change of reverse current per kelvin on four thermally coupled tabs. This threshold describes the assumed derivative. It is not the part slope, a thermal runaway prediction or a release limit.',
        release=False,hardware_verified=False)
    if check:assert read(OUT)==out
    else:dump(OUT,out)
    for k,t in outputs.items():print('bridge_slope.py',k,t['index'],t['common_A_K']*1.e6,t['row_bound_A_K']*1.e6)


if __name__=='__main__':run('--check'in sys.argv)
