"""Two independent L and C branches feeding a floating loaded return. Small-signal only."""
import numpy as np
from itertools import product

NOMINAL=(6.5,680.)
TIGHT=(.002,.001)
PARTS=(.2,.10)


def load(hz,y,l,c):
    # The original Y uses the difference of leg currents divided by differential voltage.
    s=2j*np.pi*hz
    a=.5*(1/(1/y-s*l*1.e-6)-s*c*1.e-9)
    assert a.real>0
    return a


def forward(hz,y,resistance,lp,ln,cp,cn):
    s=2j*np.pi*hz
    p=1/(resistance+s*lp*1.e-6)
    n=1/(resistance+s*ln*1.e-6)
    a=p+s*cp*1.e-9+y
    b=n+s*cn*1.e-9+y
    den=a*b-y*y
    assert np.min(abs(den))>0
    vp=.5*(p*b-n*y)/den
    vn=.5*(p*y-n*a)/den
    return vp-vn,.5*(vp+vn)


def selected(l,c):return (l,l,c,c)


def make(tol,levels=(-1.,1.)):
    factors=np.asarray(list(product(levels,repeat=4)),float)
    center=np.repeat(NOMINAL,2)
    return center*(1+factors*np.repeat(tol,2))


def verify():
    # Compare with an independent complex nodal solve. Check interchange and matched modes.
    for f in (1000.,20000.):
        w=2j*np.pi*f
        y=.18-.012j
        r=.15
        for lp,ln,cp,cn in make(PARTS,(-1.,0.,1.)):
            a=1/(r+w*lp*1.e-6)
            b=1/(r+w*ln*1.e-6)
            v=np.linalg.solve([[a+w*cp*1.e-9+y,-y],[-y,b+w*cn*1.e-9+y]],[a*.5,-b*.5])
            d,c=forward(f,y,r,lp,ln,cp,cn)
            assert abs(d-v[0]+v[1])<1.e-12 and abs(c-v.mean())<1.e-12
            m,n=forward(f,y,r,ln,lp,cn,cp)
            assert abs(m-d)<1.e-12 and abs(n+c)<1.e-12
            if lp==ln and cp==cn:
                yl=2*y+w*cp*1.e-9
                seen=1/(w*lp*1.e-6+1/yl)
                assert abs(load(f,seen,lp,cp)-y)<1.e-12
                assert abs(1/(1+(r+w*lp*1.e-6)*yl)-d)<1.e-12
                assert abs(c)<1.e-12
    print('pair_ac.py',2*3**4,'independent nodal checks')


if __name__=='__main__':verify()
