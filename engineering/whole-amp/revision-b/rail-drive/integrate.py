"""Compute signed supply and filter moments directly on the 14–18 cycle window."""
import numpy as np


def integrate(meter,deck,t,w,volt):
    x,v=meter.section(t,w,13/20000,18/20000)
    cur=meter.currents(deck,v)
    dt=np.diff(x)/(x[-1]-x[0])
    direct=sum(meter.product(x,v[k],cur[f]) for k,f in (("srcp","L1"),("srcn","L2")))
    # Each pulse segment uses linear I, V and quadratic bus current. Three Gauss points integrate fourth order.
    result=np.zeros((7,7))
    for z,a in zip((.5-np.sqrt(.15),.5,.5+np.sqrt(.15)),(5/18,4/9,5/18)):
        def at(v):
            return (1-z)*v[:-1]+z*v[1:]
        p,n,low=map(at,(cur["L1"],cur["L2"],cur["low"]))
        rail=(at(v["srcp"])*p+at(v["srcn"])*n)/volt
        y=np.stack((p,n,low,p-low,n+low,rail,np.ones_like(rail)))
        result+=(y*(a*dt))@y.T
    assert np.min(np.linalg.eigvalsh(result))>-1.e-10
    assert abs(volt*result[5,6]-direct)<1.e-9 and abs(result[-1,-1]-1)<1.e-9
    return result
