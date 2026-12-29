"""Refer the final wet-path voltage and output injection to a common sinusoidal input."""
from math import isfinite,sqrt,pi

NODES=('out','io','bo','be')
STIMULUS={'source':1.,'command':.01}
CAPS=('C630','C631')


def phasor(r,name,idx=-1):
    point=r['cycles'][idx][name]
    return complex(point['re'],point['im'])


def transfer(r,idx=-1):
    assert r['mode'] in ('source','command','test')
    inlet={'source':'in','command':'target'}.get(r['mode'])
    x=phasor(r,inlet,idx) if inlet else r['amplitude']
    assert abs(x-r['amplitude'])<.001*r['amplitude']
    return {n:phasor(r,n,idx)/x for n in NODES}


def change(y,z):
    # The test source injects positive current into out. Delta is added conductance.
    dy=1/10000.1-1/110000
    scale=-dy*y['out']/(1+dy*z['out'])
    return {n:y[n]+z[n]*scale for n in NODES}


def spread(a,b):
    return max(abs(a[n]-b[n])for n in NODES)


def last_cycle(r):
    assert len(r['cycles'])==3
    a=transfer(r)
    return max(spread(a,transfer(r,i))for i in (0,1))


def sine(r,name):
    # RMS of every segment of the piecewise-linear waveform versus one Fourier term.
    q=r['cycles'][-1][name]
    c={'C630':1.e-11,'C631':1.e-9}[name]
    i=q['i_rms_A']
    term=2*pi*r['f_Hz']*c*abs(phasor(r,name))/sqrt(2)
    assert i>=0 and isfinite(i)
    return dict(rms_A=i,first_A=term,ripple_V=q['rms'],dc_V=q['mean'],trial_W=i*i*.1)


def test_change():
    # Use an unrelated 40 Ω output with series feedback removed.
    z=dict.fromkeys(NODES,0j)
    y=dict.fromkeys(NODES,0j)
    z['out']=1/(1/40+1/110000)
    y['out']=z['out']/40
    assert abs(change(y,z)['out']-10000.1/10040.1)<1.e-12
