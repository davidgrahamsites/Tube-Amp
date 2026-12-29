"""Quasistatic charge in two layered half spaces and a finite copper thickness."""
from dataclasses import dataclass
import numpy as np
from scipy.fft import dctn,idctn
from scipy.sparse.linalg import LinearOperator,cg

# 2022 CODATA value in pF/mm.
EPS0=.0088541878188


@dataclass(frozen=True)
class Medium:
    gap: float=.2
    er: float=4.5
    foil: float=.07
    cap: float=0.
    coating_er: float=1.
    above: float=5.
    steps: int=2


def shunt(k,m):
    # Dirichlet bottom and insulated ceiling. Propagate the air load through a cover.
    b=k.copy()
    b[0,0]=1
    lower=m.er*b/np.tanh(m.gap*b)
    lower[0,0]=m.er/m.gap
    top=np.tanh(k*m.above)
    coat=m.coating_er
    t=np.tanh(k*m.cap)
    upper=k*coat*(top+coat*t)/(coat+top*t)
    return lower,upper


def operator(shape,h,m):
    ny,nx=shape
    assert h>0 and m.er>=1 and m.gap>0 and m.cap>=0 and m.above>0
    kx,ky=[(2/h)*np.sin(np.pi*np.arange(n)/(2*n)) for n in (nx,ny)]
    k2=ky[:,None]**2+kx[None,:]**2
    bottom,top=shunt(np.sqrt(k2),m)
    nz=1 if m.foil==0 else m.steps+1
    assert nz>=1 and (nz>1 or m.foil==0)
    depth=(m.foil/m.steps if nz>1 else 0.)
    local=np.full(nz,m.coating_er*depth)
    local[[0,-1]]*=.5
    diag=local[:,None,None]*k2
    diag[0]+=bottom
    diag[-1]+=top
    link=m.coating_er/depth if nz>1 else 0.

    def apply(a):
        q=idctn(diag*dctn(a,type=2,axes=(-2,-1),norm='ortho'),
                 type=2,axes=(-2,-1),norm='ortho')
        if nz>1:
            dz=(a[1:]-a[:-1])*link
            q[:-1]-=dz
            q[1:]+=dz
        return q
    return nz,apply


def solve(labels,h,m,excite,count,tol=1.e-10):
    # Eliminate all known equipotential cells before solving for the dielectric.
    nz,apply=operator(labels.shape,h,m)
    shape=(nz,*labels.shape)
    fixed=labels>0
    assert 0<excite<=count and np.any(labels==excite) and labels.max()<=count
    size=int(np.prod(shape))
    mask=np.broadcast_to(fixed,shape).ravel()
    value=np.broadcast_to((labels==excite).astype(float),shape)

    def op(u):
        w=u.copy()
        w[mask]=0.
        z=apply(w.reshape(shape)).ravel()
        z[mask]=u[mask]
        return z

    rhs=-apply(value).ravel()
    rhs[mask]=0.
    A=LinearOperator((size,size),matvec=op,dtype=float)
    steps=[]
    v,err=cg(A,rhs,rtol=tol,atol=0.,maxiter=420,callback=lambda x:steps.append(None))
    assert not err and np.isfinite(v).all(),(err,len(steps))
    field=value+v.reshape(shape)
    q=apply(field)
    residual=float(np.linalg.norm(q.ravel()[~mask])/max(1.,np.linalg.norm(rhs)))
    assert residual<5*tol and field.min()>-1e-7 and field.max()<1+1e-7
    factor=EPS0*h*h
    terms=np.bincount(labels.ravel(),weights=q.sum(axis=0).ravel(),minlength=count+1)*factor
    plane=float(field[0].sum()*factor*m.er/m.gap)
    energy=float(np.sum(field*q)*factor)
    assert np.isclose(terms[excite],energy,rtol=2e-8,atol=1.e-9)
    assert np.isclose(terms[1:].sum(),plane,rtol=1.e-7,atol=1.e-9)
    assert terms[excite]>0 and plane>0 and np.delete(terms[1:],excite-1).max(initial=0)<1.e-8
    return terms,dict(iterations=len(steps),relative_residual=residual,plane_pF=plane,
             energy_check_pF=energy,charge_error_pF=float(abs(terms[1:].sum()-plane)))
