"""Measure the two bridge legs and passive return at each recorded resistance and capacitance."""
import numpy as np

CHOKE=.0695
SWITCH=.090
K=.00393


def cycle(t,w,hz,d,number,port_pF):
    # Integrate two linearly interpolated channels exactly on each partial interval.
    def scalar(ref):
        a,=[k for k in d.splitlines()if k.startswith(ref+' ')]
        return float(a.rsplit(' ',1)[-1])
    left=(number-1)/hz
    right=number/hz
    assert t[0]<=left and t[-1]>=right-1.e-10 and np.all(np.diff(t)>0)
    x=np.r_[left,t[(t>left)&(t<right)],right]
    h=np.diff(x)*hz
    def v(k):return np.interp(x,t,w[k])
    def product(a,b):
        return float(h@(2*a[:-1]*b[:-1]+a[:-1]*b[1:]+a[1:]*b[:-1]+2*a[1:]*b[1:])/6)
    def rms(a):return product(a,a)**.5
    def rate(value,a):return float(.5*value*hz*(a[-1]**2-a[0]**2))
    rp,rn=scalar('Rbridgep'),scalar('Rbridgen')
    assert .09<rp==rn<.4
    lo,hi=scalar('Rlowcopper'),scalar('Rhighcopper')
    assert .49<lo<.9 and 160<hi<215
    turns=scalar('Eturns')
    assert turns==scalar('Fload')
    assert (d.splitlines().count(f'Cport port 0 {port_pF}p')==1) if port_pF else 'Cport port 0 ' not in d
    ep,en,fp,fn,load=[v(k) for k in ('srcp','srcn','fp','fn','port')]
    ip=(ep-v('legp'))/rp
    ineg=(en-v('legn'))/rn
    low=(fp-v('aftercu'))/lo
    high=(v('winding')-load)/hi
    im=low-turns*high
    port=product(load,high)
    watts=product(ep,ip)+product(en,ineg)
    common=product((ep+en)*.5,ip+ineg)
    differential=product(ep-en,(ip-ineg)*.5)
    assert abs(watts-common-differential)<1.e-9
    stored=dict(choke_P=rate(scalar('Lfilterp'),ip),choke_N=rate(scalar('Lfiltern'),ineg),
                filter_P=rate(scalar('Cfilterp'),fp),filter_N=rate(scalar('Cfiltern'),fn),
                leakage=rate(scalar('Lleak'),low),magnetizing=rate(scalar('Lmag'),im),
                port_C=rate(port_pF*1.e-12,load))
    losses=dict(switch_P=SWITCH*product(ip,ip),switch_N=SWITCH*product(ineg,ineg),
             choke_P=(rp-SWITCH)*product(ip,ip),choke_N=(rn-SWITCH)*product(ineg,ineg),
             low=lo*product(low,low),high=hi*product(high,high))
    delivered=port-stored['port_C']
    error=watts-sum(losses.values())-delivered-sum(stored.values())
    assert 0.<watts and min(losses.values())>=0.
    sense=v('filter_draw')
    filter_A=product(sense,np.ones_like(sense))
    assert 0.<filter_A<.01
    return dict(cycle=number,intervals=len(x)-1,output_W=watts,common_W=common,differential_W=differential,
         losses_W=losses,receiving_port_W=delivered,stored_W=stored,error_W=error,
         rms_A=dict(positive=rms(ip),negative=rms(ineg),low=rms(low),high=rms(high),magnetizing=rms(im)),
         peak_A=float(max(np.max(abs(ip)),np.max(abs(ineg)))),
         limits_V=[float(min(np.min(ep),np.min(en))),float(max(np.max(ep),np.max(en)))],
         filter_A=filter_A,filter_peak_A=float(max(sense)),port_peak_V=float(max(abs(load))),
         low_terminal_peak_V=float(max(abs(fp-fn))))
