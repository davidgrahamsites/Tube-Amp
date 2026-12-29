"""Account for both bridge terminals and each winding branch in one complete tone cycle."""
import numpy as np


def record(t,w,hz,deck,end):
    a,b=(end-1)/hz,end/hz
    assert t[0]<=a and t[-1]>=b-1e-11 and np.all(np.diff(t)>0)
    x=np.r_[a,t[(t>a)&(t<b)],b]
    assert len(x)>1100
    dt=np.diff(x)
    def params(name):
        card,=[s for s in deck.splitlines() if s.startswith(name+' ')]
        return float(card.split()[-1])
    def v(key):
        return np.interp(x,t,w[key])
    def mean(y):
        return float(np.trapezoid(y,x)*hz)
    def power(u,i):
        # Exact product integral when the two records are linear between solver points.
        return float(hz*np.sum(dt*(2*u[:-1]*i[:-1]+u[:-1]*i[1:]+u[1:]*i[:-1]+2*u[1:]*i[1:]))/6)
    def rate(k,u):
        return float(.5*k*(u[-1]**2-u[0]**2)*hz)
    def rms(y):
        return power(y,y)**.5
    ep,en=v('srcp'),v('srcn')
    legp,legn=v('legp'),v('legn')
    fp,fn=v('fp'),v('fn')
    vport=v('port')
    assert params('Rbridgep')==params('Rbridgen')==.1595
    assert params('Rlowcopper')==.5 and params('Rhighcopper')==172.5
    assert params('Eturns')==params('Fload')
    ip,ineg=(ep-legp)/.1595,(en-legn)/.1595
    il=(fp-v('aftercu'))/.5
    ih=(v('winding')-vport)/172.5
    im=il-params('Fload')*ih
    total=power(ep,ip)+power(en,ineg)
    common=power((ep+en)*.5,ip+ineg)
    diff=power(ep-en,(ip-ineg)*.5)
    assert abs(total-common-diff)<1.e-9
    paths=dict(bridge=.1595*(power(ip,ip)+power(ineg,ineg)),low=.5*power(il,il),high=172.5*power(ih,ih),
               port=power(vport,ih))
    stored=dict(positive_filter=rate(params('Lfilterp'),ip)+rate(params('Cfilterp'),fp),
                negative_filter=rate(params('Lfiltern'),ineg)+rate(params('Cfiltern'),fn),
                leakage=rate(params('Lleak'),il),magnetizing=rate(params('Lmag'),im))
    balance=total-sum(paths.values())-sum(stored.values())
    return dict(cycle=end,steps=len(x)-1,output_W=total,differential_W=diff,common_W=common,
         terms_W=paths,stored_rate_W=stored,error_W=balance,rms_A=[rms(ip),rms(ineg),rms(il),rms(ih)],
         bridge_peak_A=float(max(np.max(np.abs(ip)),np.max(np.abs(ineg)))),low_peak_A=float(np.max(np.abs(il))),
         limits_V=[float(min(np.min(ep),np.min(en))),float(max(np.max(ep),np.max(en)))],
         filter_A=mean(v('filter_draw')),filter_peak_A=float(max(v('filter_draw'))))
