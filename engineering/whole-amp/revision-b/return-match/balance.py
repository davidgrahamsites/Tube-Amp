"""Test measured pair averages and individual spread as two separate selection limits."""
from itertools import product
import numpy as np
import pair_ac as ac
import spread

def make(average,individual,levels=5):
    nominal=np.array(ac.NOMINAL)
    delta=np.array(ac.TIGHT)
    assert 0<=average<=individual
    def pairs(v,d):
        a=[]
        for x in np.linspace(-average,average,levels) if average else [0.]:
            radius=individual-abs(x)
            for y in np.linspace(-radius,radius,levels) if radius else [0.]:
                a.append([v*(1+d*(x+y)),v*(1+d*(x-y))])
        return a
    u,v=[pairs(base,tol) for base,tol in zip(nominal,delta,strict=True)]
    z=np.array([x+y for x,y in product(u,v)])
    assert len(np.unique(z,axis=0))==len(z)
    frac=(z/np.repeat(nominal,2)-1)/np.repeat(delta,2)
    assert np.max(abs(frac))<=individual+1.e-10
    assert np.max(abs(frac.reshape((-1,2,2)).mean(axis=2)))<=average+1.e-10
    return z


def compare(rows,levels=5):
    output=[]
    for average,individual in ((1,5),(2,5),(1,10),(2,10),(1,25),(2,25),(1,50),(2,50),(0,100),(1,100)):
        catalog=make(average,individual,levels)
        for cal in (True,False):
            output.append(dict(average=average,individual=individual,levels=levels,
                          **spread.bound(rows,catalog,cal)))
    return output
