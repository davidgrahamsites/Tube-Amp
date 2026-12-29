"""T2 excitation only. Separate from the existing bank charging calculation."""
from itertools import product
import numpy as np


def excitation(selector, step_us):
    base = 115 if selector==120 else 230
    hz = 60 if selector==120 else 50
    # Borrow the T1 core sensitivity, including residual flux. No Triad B-H curve.
    rows=np.array(list(product(range(0,180,15),[-.75,0,.75],[1.05,1.25],[.002,.02],[8,24],[.35,.60],[.75,1.25])))
    phase, rem, knee, sat, l0, copper, factor = rows.T
    phase=np.deg2rad(phase)
    phi0=base*np.sqrt(2)/(2*np.pi*50)
    rem=rem*phi0
    knee=knee*phi0
    l0=l0*(base/115)**2
    r=(base**2/100)*.09*factor*copper*(1-.00393*25)
    dt=step_us*1e-6
    p=rem
    sq=peak=np.zeros_like(p)
    gain=(1/sat-1)/l0
    def current(phi):
        return (phi-rem)/l0+gain*(np.maximum(phi-knee,0)+np.minimum(phi+knee,0))
    for j in range(round(.100/dt)):
        v=selector*1.1*np.sqrt(2)*np.sin(2*np.pi*hz*(j+.5)*dt+phase)
        i=current(p+.5*dt*(v-r*current(p)))
        p=p+dt*(v-r*i)
        sq=sq+i*i*dt
        peak=np.maximum(peak,abs(i))
    return rows,sq,peak

if __name__=="__main__":
    for s in (120,220):
        r,x,p=excitation(s,20)
        print(s,len(r),x.min(),x.max(),p.max(),r[x.argmax()])
        for lim in [1,2,3,4,5,6,8,12,15,20]:print(lim,np.sum(x>lim))

