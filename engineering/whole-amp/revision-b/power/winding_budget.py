"""Solve the positive-gain and offset budget for a fixed sequence of ADC samples."""
import numpy as np
from winding_monitor import s,RATE,SLOW,monitor

SPREAD=.0005
HALF_COUNT=s.ADC_FS/(2*(2**23-1))
N=RATE//10


def statistics(current):
    # current includes the previous 100 ms. The seed is its measured mean square.
    assert current.shape==(9*N,)
    seed=float(current[:N].mean())
    return seed,monitor.state(current[N:],RATE,seed)


def form(v,mask):
    # A, B, C for (g * |I| + d)^2 on the selected half cycles.
    a=mask*abs(v)/s.SHUNT
    p=[statistics(y) for y in (a*a,2*a,mask.astype(float))]
    return np.array([item[0] for item in p]),np.stack([item[1]for item in p])


class Response:
    def __init__(self,series):
        self.tags=[x[0] for x in series]
        self.start=np.stack([x[1] for x in series],axis=1)
        self.history=np.stack([x[2] for x in series],axis=1)
        self.memory=np.exp(-np.arange(1,8*N+1)/RATE)
        assert self.history.shape==(3,12,8*N) and self.start.shape==(3,12)

    def values(self,error,offset,spread):
        assert 0<=error<=.0201 and 0<=offset<=.0001001
        g=1+error
        d=(offset+HALF_COUNT)/s.SHUNT
        factors=np.array([g*g,g*d,d*d])
        h0=factors@self.start
        delta=(np.sqrt(h0)+spread)**2-h0
        return np.einsum('i,ijk->jk',factors,self.history)+delta[:,None]*self.memory

    def maxima(self,error,offset,spread):
        h=self.values(error,offset,spread)
        assert np.isfinite(h).all() and np.min(h)>0.
        p=h[:,4*N:]
        j,k=np.unravel_index(np.argmax(p),p.shape)
        tag=self.tags[j]
        peak=float(p[j,k]**.5)
        crossings=p.max(axis=1)>=SLOW**2
        return dict(first_A=float(h[:,:4*N].max()**.5),second_A=peak,
              margin_A=SLOW-peak,phase=tag[0],skew_s=tag[1],half=tag[2],
              time_s=(7*N+int(k)+tag[0]/2)/RATE,trigger_groups=int(crossings.reshape(6,2).any(axis=1).sum()))

    def critical_gain(self,offset,spread=SPREAD):
        # Report an interval around equality. Crossing is inclusive.
        a,b=0.,.020
        def clear(e):return float(self.values(e,offset,spread).max())<SLOW**2
        if not clear(a):return dict(status='crosses_at_zero_gain_error')
        if clear(b):return dict(status='below_at_current_budget',lower=b)
        for _ in range(22):
            m=(a+b)/2.
            if clear(m):a=m
            else:b=m
        assert clear(a) and not clear(b)
        return dict(status='bracketed',lower=a,upper=b)


def build(raw):
    series=[]
    checks=[]
    for phase,(times,v,ref) in enumerate(raw):
        assert len(v)==11*N and abs(times[3*N]-.3-phase*.5/RATE)<1e-10
        v=v[2*N:]
        for skew in (-s.PHASE_SKEW,0.,s.PHASE_SKEW):
            pos=np.interp(times-skew,times,ref)[2*N:]>=0
            for half,mask in enumerate((pos,~pos)):
                series.append(((phase,skew,half),*form(v,mask)))
                checks.append((v,mask))
    replay=Response(series)
    # Rebuild the filter directly at both limits and one intermediate setting.
    worst=0.
    for e,off,span in ((.020,.0001,0.),(.015,.0001,SPREAD),(.0175,.00005,-SPREAD)):
        h=replay.values(e,off,span)
        for i,(v,mask) in enumerate(checks):
            sq=(mask*((1+e)*abs(v)/s.SHUNT+(off+HALF_COUNT)/s.SHUNT))**2
            seed=(float(np.mean(sq[:N]))**.5+span)**2
            candidate=monitor.state(sq[N:],RATE,seed)
            worst=max(worst,float(np.max(abs(candidate-h[i]))))
    assert worst<1.e-11,worst
    return replay,worst
