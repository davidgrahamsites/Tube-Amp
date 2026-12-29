"""Measure equal time windows. Integrate linear segments exactly, including both charging currents."""
from unittest.mock import patch
import numpy as np
from command import h,HZ

FIRST=14
FINAL=18


def scalar(deck,ref):
    line,=[s for s in deck.splitlines() if s.startswith(ref+' ')]
    return float(line.rsplit(' ',1)[1])


def section(t,w,a,b):
    assert t[0]<=a<b<=t[-1]+1.e-10
    x=np.r_[a,t[(t>a)&(t<b)],b]
    assert np.min(np.diff(x))>0
    return x,{k:np.interp(x,t,v)for k,v in w.items()}


def mean(x,f):
    return float(np.diff(x)@(f[:-1]+f[1:])/(2*(x[-1]-x[0])))


def product(x,p,q):
    z=2*p[:-1]*q[:-1]+p[:-1]*q[1:]+p[1:]*q[:-1]+2*p[1:]*q[1:]
    return float(np.diff(x)@z/(6*(x[-1]-x[0])))


def phasor(x,y):
    # Exact integral of each linear segment at 20 kHz. Use a series for its odd part.
    om=2*np.pi*HZ
    dx=np.diff(x)
    a=dx*om/2
    assert np.max(a)<.01
    center=om*(x[1:]+x[:-1])/2
    phase=np.exp(-1j*center)
    mid=(y[:-1]+y[1:])*.5
    odd=(y[1:]-y[:-1])*.5
    c=np.sinc(a/np.pi)
    d=-a/3+a**3/30-a**5/840
    return complex(2*np.sum(dx*phase*(mid*c+1j*odd*d))/(x[-1]-x[0]))


def currents(d,w):
    def f(s):return scalar(d,s)
    ip=(w['srcp']-w['legp'])/f('Rbridgep')
    im=(w['srcn']-w['legn'])/f('Rbridgen')
    il=(w['fp']-w['aftercu'])/f('Rlowcopper')
    ih=(w['winding']-w['port'])/f('Rhighcopper')
    return dict(L1=ip,L2=im,C17=ip-il,C18=im+il,low=il,high=ih,C_return=ip+im)


def channel(x,a):
    p=product(x,a,a)
    dc=mean(x,a)
    audio=abs(phasor(x,a))**2/2
    extra=p-dc*dc-audio
    assert extra>-1.e-8
    return dict(rms_A=p**.5,mean_A=dc,fundamental_rms_A=audio**.5,other_rms_A=max(0.,extra)**.5,
                abs_peak_A=float(np.max(abs(a))))


def charge(x,u,i,c):
    trend=(u[-1]-u[0])*c
    actual=mean(x,i)*(x[-1]-x[0])
    return dict(delta_C=float(trend),integrated_C=float(actual),difference_C=float(actual-trend),
                vmin=float(np.min(u)),vmax=float(np.max(u)))


def window(t,w,q,d):
    x,v=section(t,w,(FIRST-1)/HZ,FINAL/HZ)
    assert abs((FINAL-FIRST+1)/HZ-0.00025)<1.e-12
    cur=currents(d,v)
    metrics={n:channel(x,a)for n,a in cur.items()}
    caps={}
    for ref,s in [('C17','p'),('C18','n')]:
        c=scalar(d,'Cfilter'+s)
        u=v['f'+s]
        caps[ref]=dict(capacitance_nF=1.e9*c,**charge(x,u,cur[ref],c))
    assert np.max(abs(cur['C17']+cur['C18']-cur['C_return']))<1.e-10
    # The edge corrections at 376 and 424 kHz repeat every five audio periods.
    with patch.object(h.v.j.cm,'SWITCH',q['switch_ohm']):
        rows=[h.v.j.cm.cycle(t,w,HZ,d,n,q['pf'])for n in range(FIRST,FINAL+1)]
    def avg(fn):return float(np.mean([fn(r)for r in rows]))
    watts={k:avg(lambda r:r[k])for k in ('output_W','common_W','differential_W','receiving_port_W','error_W','filter_A')}
    losses={k:avg(lambda r:r['losses_W'][k])for k in rows[0]['losses_W']}
    stored={k:avg(lambda r:r['stored_W'][k])for k in rows[0]['stored_W']}
    direct=sum(product(x,v[n],cur[m])for n,m in [('srcp','L1'),('srcn','L2')])
    assert abs(watts['output_W']-direct)<1.e-8
    for label,s in [('L1','P'),('L2','N')]:
        assert abs(metrics[label]['rms_A']**2*q['switch_ohm']-losses['switch_'+s])<1.e-10
    residual=direct-sum(losses.values())-sum(stored.values())-watts['receiving_port_W']
    assert abs(watts['error_W']-residual)<1.e-10
    levels=[]
    for n in range(FIRST,FINAL+1):
        u,y=section(t,{'level':w['fx_return']},(n-1)/HZ,n/HZ)
        levels.append(abs(phasor(u,y['level'])))
    target=h.LIMITS
    level=abs(phasor(x,v['fx_return']))
    starter=currents(d,w)
    a=scalar(d,'Rhighcopper')
    return dict(start_cycle=FIRST,end_cycle=FINAL,level_Vpk=level,margin_V=min(level-target[0],target[1]-level),
        levels_Vpk=levels,cycle18_margin_V=min(levels[-1]-target[0],target[1]-levels[-1]),
        winding_high_ohm=a,channels=metrics,capacitors=caps,watts=watts,losses_W=losses,stored_W=stored,
        worst_cycle_balance_W=max(abs(s['error_W'])for s in rows),
        startup_to_end_abs_peak_A={k:float(max(abs(wave)))for k,wave in starter.items()})
