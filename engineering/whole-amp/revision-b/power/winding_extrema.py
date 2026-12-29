"""Resolve extrema inside linear circuit intervals. Keep physical currents apart from ADC readings."""
from pathlib import Path
import json
import sys
import numpy as np
import winding_math as m

START, STOP = .3, 1.1


def fast_roots(x, y, knots, period):
    # d/dt (integral over a sliding period) = i(t)^2 - i(t - T)^2.
    # On a merged segment both the sum and difference are linear. A constant
    # factor of zero makes a flat interval. Endpoints already cover it.
    a=np.interp(knots,x,y)
    b=np.interp(knots-period,x,y)
    for z in (a-b,a+b):
        j=np.flatnonzero(((z[:-1]>0)&(z[1:]<0)) | ((z[:-1]<0)&(z[1:]>0)))
        ratio=z[j]/(z[j]-z[j+1])
        yield knots[j]+ratio*(knots[j+1]-knots[j])


def describe(knots,kval,where,value):
    ref=int(np.argmax(kval))
    j=int(np.argmax(value)) if len(where) else -1
    high=bool(j>=0 and value[j]>kval[ref])
    stamp,peak=(where[j],value[j]) if high else (knots[ref],kval[ref])
    return dict(candidates=len(where),peak_A=float(peak),time_s=float(stamp),
                endpoint_A=float(kval[ref]),added_A=float(peak-kval[ref]),interior=high)


def fast(t,i,start,stop,hz):
    cycle=1./hz
    knots,kval=m.period(t,i,start,stop,hz)
    x,y=m.window(t,i,start-cycle,stop)
    acc=np.r_[0.,np.cumsum(m.integral(x,y))]
    roots=np.concatenate(list(fast_roots(x,y,knots,cycle)))
    if not len(roots):return describe(knots,kval,[],[])
    lo=np.maximum(x[0],roots-cycle)
    ms=(m.cumulative_at(x,y,acc,roots)-m.cumulative_at(x,y,acc,lo))/cycle
    assert ms.min()>-1.e-10
    return describe(knots,kval,roots,np.sqrt(np.maximum(0,ms)))


def advance(z,a,b,h):
    # One-second mean-square state. Use the integrating factor with a
    # partial-step Simpson integral. Its fourth derivative gives an error bound.
    e=np.exp(-h)
    return z*e+h*(e*a*a+np.sqrt(e)*(a+b)**2+b*b)/6.


def slow(t,i,start,stop):
    x,y=m.window(t,i,start,stop)
    knots,wave=m.weighted(t,i,start,stop)
    assert np.array_equal(x,knots)
    z=wave**2
    a,b,h=y[:-1],y[1:],np.diff(x)
    assert np.min(h)>0
    assert np.max(abs(advance(z[:-1],a,b,h)-z[1:]))<5.e-12
    # The derivative is i^2 - z. On every falling segment of i^2, it has at
    # most one positive-to-negative crossing. A rising segment has none.
    crossing=(a*b<0.)
    falling=(abs(a)>abs(b))|crossing
    j=np.flatnonzero(falling & (a*a>z[:-1]) & ((b*b<z[1:])|crossing))
    lo=np.zeros(len(j))
    hi=np.ones(len(j))
    flip=crossing[j]
    hi[flip]=a[j[flip]]/(a[j[flip]]-b[j[flip]])
    for _ in range(46):
        r=(lo+hi)*.5
        end=a[j]+r*(b[j]-a[j])
        state=advance(z[j],a[j],end,r*h[j])
        rising=end*end>state
        lo=np.where(rising,r,lo)
        hi=np.where(rising,hi,r)
    r=(lo+hi)*.5
    end=a[j]+r*(b[j]-a[j])
    state=advance(z[j],a[j],end,r*h[j])
    if len(j):assert np.max(abs(end*end-state))<1.e-10
    q=describe(knots,wave,x[j]+r*h[j],np.sqrt(state))
    lim=np.maximum(abs(a),abs(b))
    diff=abs(b-a)
    # The ratios h and h/tau coincide numerically here. Use e^(s-h) <= 1.
    bound=h**3*((h*lim)**2+8*h*lim*diff+12*diff**2)/2880.
    q['quadrature_bound_A2']=float(np.sum(bound))
    return q


def check_math():
    t=np.linspace(0,1.1,11001)
    for v in (-.32,0.,.32):
        for r in [fast(t,np.full_like(t,v),START,STOP,50),slow(t,np.full_like(t,v),START,STOP)]:
            assert abs(r['peak_A']-abs(v))<1.e-10
    # The triangle has a unique one-period maximum halfway across each ramp.
    t=np.array([0.,.2,.3,.32,.34,1.1])
    y=np.array([0.,0.,0.,1.,0.,0.])
    q=fast(t,y,.3,1.1,50.)
    assert q['interior'] and abs(q['time_s']-.33)<1.e-12
    assert abs(q['peak_A']-np.sqrt(7/12))<1.e-12
    # Coarse and fine slow integrals meet at the same falling-edge maximum.
    u=np.linspace(.1,1.1,100001)
    r=slow(t,y,.3,.34)
    s=slow(u,np.interp(u,t,y),.3,.34)
    assert r['interior'] and 8.e-5<r['added_A']<9.e-5
    assert abs(s['peak_A']-r['peak_A'])<1.e-6
    assert abs(s['time_s']-r['time_s'])<1.e-7
    assert abs(r['peak_A']**2-s['peak_A']**2)<r['quadrature_bound_A2']
    print('winding_extrema.py analytic controls passed',flush=True)


def run(root,line,n,verify):
    import winding_energy as src
    from winding_capture import d,sha,read
    path=d.E/f'winding-energy-{line}-{n}.json'
    v=read(path)
    meta,x,c,receipt=src.signals(root,line,n)
    assert v['capture']==receipt and all(v[k]==w for k,w in meta.items())
    deps=[path,*map(Path,[__file__,m.__file__,src.__file__,src.capture.__file__])]
    inputs={p.name:sha(p) for p in deps}
    arms={}
    for name in v['arms']:
        t=x['time']
        i=c[name]
        q=dict(fast=fast(t,i,START,STOP,meta['line_hz']),slow=slow(t,i,START,STOP))
        for k,r in q.items():
            assert abs(v['arms'][name][k]['peak_A']-r['endpoint_A'])<1.e-10
        arms[name]=q
    assert inputs=={p.name:sha(p) for p in deps}
    record=dict(line=line,steps=n,inputs=inputs,arms=arms,hardware_verified=False,release=False,
                method='Continuous extrema of the interpolated winding samples only. The one-cycle integral uses every interior root where the current equals plus or minus its delayed value. The one-second state uses the falling square and a 46-step bisection. The quadrature bound excludes roundoff and circuit error. No change to the ADC calculation.')
    dest=d.E/f'winding-extrema-{line}-{n}.json'
    if verify:assert read(dest)==record
    else:dest.write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')
    print('winding_extrema.py',line,n,{k:max(r[k]['added_A'] for r in arms.values()) for k in ('slow','fast')},flush=True)


if __name__=='__main__':
    check_math()
    for arg in sys.argv[2:]:
        if not arg.startswith('--'):run(Path(sys.argv[1]),*map(int,arg.split(':')),'--check' in sys.argv)
