"""Recover net charge from existing ideal PWM records. No circuit solves or new traces."""
from math import sqrt
import numpy as np
from inputs import read,digest,CASES,CACHE,P

START,END,WINDOW=13/20000,18/20000,1/20000


def extrema(t,a,b,c):
    # a + b*u + c*u² on each unit interval. Include any internal extremum.
    assert len(t)==len(a)+1
    u=np.divide(-.5*b,c,out=np.zeros_like(a),where=c!=0).clip(0,1)
    mid=a+u*(b+c*u)
    return float(min(a.min(),(a+b+c).min(),mid.min())),float(max(a.max(),(a+b+c).max(),mid.max()))


def spans(t,a,b,c,width):
    # Integrate a piecewise quadratic current, then maximize every possible sliding span.
    dt=np.diff(t)
    assert dt.min()>0 and t[-1]-t[0]>width>0
    q=np.r_[0.,np.cumsum(dt*(a+b/2+c/3))]
    def point(x):
        i=(np.searchsorted(t,x,side='right')-1).clip(0,len(a)-1)
        u=(x-t[i])/dt[i]
        return q[i]+dt[i]*u*(a[i]+u*(b[i]/2+u*c[i]/3)),a[i]+u*(b[i]+u*c[i])
    xx=np.unique(np.r_[t[t<t[-1]-width],t[t>t[0]+width]-width,t[0],t[-1]-width])
    def delta(x):
        h,j=point(x+width)
        k,l=point(x)
        return h-k,j-l
    y,f=delta(xx)
    # Piecewise quadratic derivative. Express it in Bernstein units of the local interval.
    g=delta((xx[1:]+xx[:-1])/2)[1]
    p=2*(f[1:]+f[:-1]-2*g)
    n=f[1:]-f[:-1]-p
    h=f[:-1]
    disc=n*n-4*p*h
    x=-.5*(n+np.copysign(np.sqrt(disc.clip(0)),n))
    roots=[np.divide(j,k,out=np.zeros_like(k),where=k!=0)for j,k in [(x,p),(h,x)]]
    vals=[y]
    for u in roots:
        good=(disc>=0)&(u>0)&(u<1)
        vals.append(delta((xx[:-1]+u*np.diff(xx))[good])[0])
    full=np.concatenate(vals)
    # A bound for all shorter intervals, including the instant of maximum ESR loss.
    mean=q[-1]/(t[-1]-t[0])
    i_min,i_max=extrema(t,a,b,c)
    swing=np.ptp(q-mean*(t-t[0]))+2*dt.max()*max(i_max-mean,mean-i_min)
    return dict(mean_A=float(mean),min_A=i_min,max_A=i_max,net_uC=[float(v)*1e6 for v in (full.min(),full.max())],
        shorter_max_uC=float((max(0.,mean)*width+swing)*1e6))


def sample(c,record,load):
    m=record['meta']
    tag=f"pwm-{m['key']}-{m['khz']}-{m['ns']}"
    trace=CACHE/(tag+'.npz')
    assert read(trace.with_suffix('.json'))==m and digest(trace)==m['sha']
    assert not m['release'] and not m['hardware_verified']
    with np.load(trace,allow_pickle=False) as ar:
        z=ar['t']
        assert z[0]<START<END<=z[-1]+1.e-10
        t=np.r_[START,z[(START<z)&(z<END)],END]
        fields=[np.interp(t,z,ar[k])for k in ('srcp','legp','srcn','legn')]
    j=c['request']
    r=j['switch_ohm']+j['choke_ohm']+j['copper']['actual_before_ohm']
    a,b,v=[np.zeros(len(t)-1)for _ in range(3)]
    for u,y in (fields[:2],fields[2:]):
        i=(u-y)/r
        a+=u[:-1]*i[:-1]/15
        b+=(np.diff(u)*i[:-1]+u[:-1]*np.diff(i))/15
        v+=np.diff(u)*np.diff(i)/15
    mat=record['moments']['second']
    mean=mat[5][6]-record['moments']['energy_sampling_error_W']/15
    current=load['active_15V_A']
    if m['ns']==10:
        second=np.diff(t)@(a*a+a*b+(b*b+2*a*v)/3+b*v/2+v*v/5)/(END-START)
        assert load['trace']==m['sha'] and abs(load['feed_rms_A']**2+mean**2-second)<1.e-9
    fixed=current-c['pulse']['reading']['watts']['output_W']/15
    assert fixed>0
    out=spans(t,a+fixed,b,v,WINDOW)
    assert abs(out['mean_A']-mean-fixed)<2.e-10
    return dict(tag=tag,trace=m['sha'],step_ns=m['ns'],points=len(t),constant_A=fixed,**out)


def active(rows):
    d=read(CASES)
    assert not d['release'] and not d['hardware_verified']
    result=[]
    for c in d['cases']:
        w=rows[f"thin-{c['key']}-{c['khz']}-C20-stress-B"]
        for item in [c['pulse'],c['refined']]:
            if item:result.append(sample(c,item,w))
    assert len(result)==8
    return result


def high_rail(values):
    # The high-rail records save moments only. Apply finite-window Cauchy, no invented pulses.
    out={}
    for k in ('fixed','increased'):
        p=read(P/f'pulse-bound-low-{k}-424.json')
        assert p['rail_V']==15.75 and p['window']==[14,18] and not p['hardware_verified']
        d=p['second'][5]
        v=sqrt(d[5]-d[6]**2)
        mean=max(a for name,a in values['same_C_A'].items()if name.startswith(k+'-'))
        high=mean+v*sqrt((END-START)/WINDOW-1)
        out[k]=dict(mean_A=mean,rail_ac_rms_A=v,max_segment_A=high,bound_uC=1e6*WINDOW*high,
                    bulk_mV=1e3*WINDOW*high/160e-6)
    return out
