"""Fitted initial components and all independent archived drift signs. No transient reruns."""
from itertools import product
import numpy as np
import calibration
import fitted

SHUNTS=np.array([267*1499/1766,267*2000/2267,267.,277.,287.,316.])


def grid():
    nominal=np.array([43200.,5100.,5490.,10000.,2.2e-6,1200e-12,784e-12,60000.,1.5e-6])
    initial=nominal.copy()
    initial[5:7]=np.array([1198.6158994490556,779.9693337364238])*1e-12
    room=np.array([.0005]*4+[.05,.0005,.0005,.20,.05])
    movement=np.array([.0006]*4+[.02,.0018,.0018,0.,.02])
    cold=initial+nominal*np.array(list(product((-1.,1.),repeat=9)))*room
    hot=nominal*movement*np.insert(np.array(list(product((-1.,1.),repeat=8))),7,0.,axis=1)
    return cold,hot


def ports(hz,x,c,delta,front):
    # Explicit elimination. Comparison tests use direct nodal solves on the same 21 links.
    s=2j*np.pi*hz
    r3,r4,r5,r6,ci,cf,cg=x[...,:7].T if x.ndim==2 else np.moveaxis(x[...,:7],-1,0)
    a,b,f,g=1/(r3+front),1/r4,1/r5,1/r6
    u=c*(s*1e-12)
    p=1/(s*ci+1/4.7e6+a+u[0,0])
    y01,y02,y03=u[0,1]-a,u[0,2],u[0,3]
    y10,y20,y30=u[1,0]-a,u[2,0],u[3,0]
    # Eliminate ACIN and DIV. The three sources after eliminating ACIN share a scale factor.
    d=1/(a+b+f+u[1,1]-y10*y01*p)
    e=u[1,2]-f-y10*y02*p
    h=u[1,3]-y10*y03*p
    i=(u[2,1]-f-y20*y01*p)*d
    j=(u[3,1]-y30*y01*p)*d
    a22=f+g+s*cf+u[2,2]-y20*y02*p-i*e
    a23=u[2,3]-g-s*cf-y20*y03*p-i*h
    a32=u[3,2]-g-y30*y02*p-j*e
    a33=g+s*(cg+delta*1e-12)+u[3,3]-y30*y03*p-j*h
    return s*ci*p*(a22*(j*y10-y30)-a32*(i*y10-y20))/(a22*a33-a23*a32)


def terminal(hz,x,ron,cap,series):
    s=2j*np.pi*hz
    ri=x[...,7]
    co=x[...,8]
    z=1/(1/ri+1/4.7e6+s*cap*1e-12)
    b=z+ron+series
    return z/b*(s*co)/(s*co+1./4.7e6+1/b)


def select(required):
    # Select using the measured cold setting only. Keep room below minimum 4500 ohm full travel.
    w=required[...,None]*SHUNTS*.999/(SHUNTS*.999-required[...,None])
    ok=(w>100.)&(w<4000.)
    assert ok.any(axis=-1).all()
    return SHUNTS[ok.argmax(axis=-1)]


def scale(fit,ratio,sign,wiper_error):
    # ri is the fitted target at calibration. Use all adverse signs at the hot endpoint.
    rf=fit['rf_ohm']
    ri=46000./((1+46000./fit['initial_leg_ohm'])/ratio-1.)-9100.
    sh=select(ri)
    worst=np.ones_like(ri)*np.inf
    travel=[]
    for selected in (sh*.999,sh*1.001):
        w=ri*selected/(selected-ri)
        travel.append(w)
        w_hot=w*(1+sign*.006)+sign*wiper_error
        s_hot=selected*(1+sign*.0015)
        r_hot=w_hot*s_hot/(w_hot+s_hot)
        gain=(1+rf/(9100*(1+sign*.0006)+r_hot))/(1+rf/fit['final_leg_ohm'])
        worst=np.minimum(worst,sign*gain)
    return worst*sign,[float(np.min(travel)),float(np.max(travel))],sorted(set(sh.tolist()))


def test_side(i,fit,reflevel,lim,board,branches,cold,drifts,target,error,wiper_error):
    sign=(1,-1)[i]
    refboard=('heavier','lighter')[i]
    c=fitted.matrix(branches[board])
    def ref(f,stage):
        parts=fit['corner'][stage]
        r=fitted.solve(f,parts,fitted.matrix(branches[refboard]),np.zeros(1),0.,False,np.zeros((1,5)))
        return abs(r[0]*parts[7]/(499+parts[7]+1/(2j*np.pi*f*parts[8])))
    base,base_hot=ref(1000.,'before'),ref(20000.,'after')
    # Keep the same specimen. Send its optical pole to the opposite end during service.
    on0=(0.,12.5)[i]
    on1=12.5-on0
    cap=470*(1+sign*.02)+(100.,0.)[i]
    r=499*(1+sign*.01)
    def initial(f):
        q=ports(f,cold,c,0.,.7*i)
        k=q/ports(f,cold,c,1.,.7*i)-1
        return abs(q*terminal(f,cold,on0,cap,r)),k
    h1,k1=initial(1000.)
    h2,k2=initial(20000.)
    goal=target*(1-sign*error)
    shift=calibration.ratio_trim(goal,h2/h1,k1,k2)
    assert np.max(abs(h2/h1*abs((1+k1*shift)/(1+k2*shift))-goal))<1e-12
    cal=h1/abs(1+k1*shift)/base/(1-sign*error)
    gain,travel,shunt=scale(fit,cal,sign,wiper_error)
    record=None
    for j in range(0,len(cold),32):
        span=slice(j,j+32)
        x=cold[span,None,:]+drifts[None,:,:]
        hot=ports(20000.,x,c,shift[span,None],.7*(1-i))
        load=terminal(20000.,x,on1,cap*(1+sign*.0018),r*(1+sign*.0015))
        level=reflevel*gain[span,None]*abs(hot*load)/base_hot
        margins=sign*(level-lim)
        a,b=np.unravel_index(margins.argmin(),margins.shape)
        v=float(margins[a,b]*1e3)
        if record is None or v<record['margin_mV']:
            record=dict(margin_mV=v,level=float(level[a,b]),initial_index=int(a+j),drift_index=int(b))
    return dict(board=board,endpoint=i,cases=len(cold)*len(drifts),worst=record,
        wiper_ohm=travel,shunt_ohm=shunt,shift_pF=[float(shift.min()),float(shift.max())])


def run(fits,levels,limits,branches,error=.0005,wiper_error=57.75):
    cold,hot=grid()
    goal=calibration.target(branches)
    rows=[test_side(i,fits[i],levels[i],limits[i],board,branches,cold,hot,goal,error,wiper_error)
          for board in fitted.BOARDS for i in (0,1)]
    return dict(wiper_error_ohm=wiper_error,cases=sum(x['cases']for x in rows),gain_error=error,ratio_error=error,target=goal,rows=rows)
