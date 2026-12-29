"""Independent cold gain and frequency ratio fitting. No heated result selects a cold setting."""
from itertools import product
import numpy as np
import fitted
import variation


def target(branches):
    # One dimensionless nominal target for both assemblies, defined at 1 kHz and 20 kHz.
    p=[43200.,5100.,5490.,1e4,2.2e-6,1198.6158994490556e-12,779.9693337364238e-12,6e4,1.5e-6]
    def raw(f):
        v=fitted.solve(f,p,fitted.matrix(branches['center']),np.zeros(1),0.,False,np.zeros((1,5)))
        return abs(v[0])*variation.response(p,f,499,0.,0.,np.inf)
    return float(raw(20000)/raw(1000))


def model(hz,parts,branches,central,pad,added=.7):
    side=np.array(list(product((0.,15.),*([(-pad,pad)]*4))))
    options=list(product(fitted.BOARDS,range(len(side))))
    extras=np.array([side[n]for b,n in options])
    mats=np.stack([fitted.matrix(branches[b])for b,n in options])
    def response(q):
        return fitted.solve(hz,parts,mats,np.full(len(mats),q),added,True,extras)
    ref=fitted.solve(hz,parts,fitted.matrix(branches[central]),np.zeros(1),0.,False,np.zeros((1,5)))[0]
    a=response(0.)
    k=a/response(1.)-1.
    # The determinant is affine in shunt admittance. Test it away from the two fit points.
    assert np.max(np.abs(a/(1+4.5*k)-response(4.5)))<1e-12
    return a[:,None],k[:,None],ref


def ratio_trim(goal,uncorrected,k1,k20):
    a=goal**2*abs(k20)**2-uncorrected**2*abs(k1)**2
    b=2*(goal**2*k20.real-uncorrected**2*k1.real)
    c=goal**2-uncorrected**2
    disc=b*b-4*a*c
    assert np.min(disc)>0 and np.min(b)>0
    return -2*c/(b+np.sqrt(disc))


def side(i,fit,level,limit,branches,models,nominal,spread,shunt,ratio_error,fit_error):
    before,after=fit['corner']['before'],fit['corner']['after']
    (h1,k1,ref1),(h20,k20,_),(hhot,khot,refhot)=models
    # Precompute the new pin gain at both initial frequencies and at the final frequency.
    count=spread['count']
    cap=spread['cap']
    top=spread['max_on']
    cols=[]
    for rs,ron,drift,cp,park,die,sign in product((494.01,503.99),(0.,top),(-1.,1.),
                           (cap*.98,cap*1.02),(4.465e6,4.935e6),(0.,spread['package']),(-1.,1.)):
        r=rs/count
        hot=min(top,max(0.,ron+drift*spread['switch']))
        cold=[variation.response(before,f,r,ron,cp,park,die)for f in (1000,20000)]
        v=variation.response(after,20000.,r*(1+sign*spread['resistor']),hot,cp*(1+.0018*sign),park,die)
        cols.append((*cold,v))
    p1,p20,phot=np.array(cols).T
    uncorrected=abs(h20/h1)*p20/p1
    b1=abs(ref1)*variation.response(before,1000,499.,0.,0.,np.inf)
    bhot=abs(refhot)*variation.response(after,20000,499.,0.,0.,np.inf)
    orientation=(1,-1)[i]
    worst=1e3
    rows=[]
    for polarity,tolerance in product((-1,1),(.999,1.001)):
        goal=nominal*(1+polarity*ratio_error)
        shift=ratio_trim(goal,uncorrected,k1,k20)
        ratio=uncorrected*abs((1+k1*shift)/(1+k20*shift))
        assert np.max(abs(ratio-goal))<2e-13
        # Only the cold ratio sets the capacitor. Only the cold 1 kHz reading sets the wiper.
        cal=abs(h1/(1+k1*shift))*p1/b1
        cal/=1-orientation*fit_error
        gain,req,w=fitted.gain_ratio(fit,i,cal,shunt*tolerance,spread['wiper'])
        v=level*gain*abs(hhot/(1+khot*shift))*phot/bhot
        margin=(v-limit)*orientation
        worst=min(worst,float(margin.min()))
        rows.append([shift.min(),shift.max(),w.min(),w.max(),req.min(),req.max()])
    arr=np.array(rows)
    return dict(count=len(rows)*shift.size,margin_mV=1000*worst,
      shift_pF=[float(arr[:,0].min()),float(arr[:,1].max())],
      wiper_ohm=[float(arr[:,2].min()),float(arr[:,3].max())],
      needed_ohm=[float(arr[:,4].min()),float(arr[:,5].max())])


def models(fits,branches,pad):
    return [[model(f,fit['corner'][state],branches,center,pad)
             for f,state in ((1000,'before'),(20000,'before'),(20000,'after'))]
           for fit,center in zip(fits,('heavier','lighter'),strict=True)]


def run(fits,levels,limits,branches,m,spread,shunts,ratio_error,fit_error,goal=None):
    reference=target(branches) if goal is None else goal
    sides=[side(i,fits[i],levels[i],limits[i],branches,m[i],reference,spread,shunts[i],ratio_error,fit_error)
        for i in (0,1)]
    return dict(target=reference,ratio_error=ratio_error,fit_error=fit_error,parts=spread,
                shunts=shunts,endpoints=sides,margin_mV=min(x['margin_mV']for x in sides))
