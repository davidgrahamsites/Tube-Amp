"""Prove equipment gaps by supporting planes for every cubic subspan."""
import numpy as np
from math import sin,radians
from numpy.linalg import norm
from geometry import grow
import speaker
from curves import contain


def objects(cfg,p,terminal):
    for k,items in p['pieces'].items():
        for b in items:
            yield k,np.array(grow(b)),0.
    for b in p['rails']:
        yield 'rail',np.array(b),0.
    yield 'tabs',np.array(terminal),0.
    s=cfg['speaker']
    swing=2*s['bolt_radius']*sin(radians(s['angular_error_deg']/2))
    def disc(label,axis,part,e):
        x,z=axis
        r,y,t=part
        return label,np.array([x-e,y,z-e,x+e,t,z+e]),r
    for part in speaker.steps(s):
        yield disc('speaker',s['axis'],part,3.)
    yield disc('adapter',s['axis'],(160,0,2),3.)
    for name,(pt,d) in speaker.fixings(s).items():
        yield disc(name,pt,d,3.+swing if name.startswith('Driver ') else 3.)


def support(c,b,rho):
    center=(c[:,0]+c[:,3])*.5
    away=center-np.clip(center,b[:3],b[3:])
    if rho:
        scale=np.maximum(0.,1.-rho/np.maximum(1.e-13,np.hypot(away[:,0],away[:,2])))
        away[:,0]*=scale
        away[:,2]*=scale
    ds=norm(away,axis=1)
    if ds.min()<1.e-12:
        return 0.
    unit=away/ds[:,None]
    corner=center-away
    return float((np.einsum('ijk,ik->ij',c,unit)-np.einsum('ij,ij->i',corner,unit)[:,None]).min())


def check(row,limits,obs):
    c,r=row['c'],row['r']
    start,end=row['sides']
    lower,upper=(c.min(axis=(0,1)),c.max(axis=(0,1)))
    closest={'wall':float(min(lower.min(),(np.array(limits)-upper).min())-r)}
    # Suppress contact only at the component carrying the terminal. Include
    # spans across the boundary. Check the initial exit direction separately.
    def trim(curve):
        # Bound the actual exit at the terminal to 0.005 mm. Include the
        # full subspan straddling r+3 mm. Never trim on the other end.
        last=np.searchsorted(np.cumsum(norm(curve[:,3]-curve[:,0],axis=1)),r+3.)+1
        small,_,upper=contain(curve[:last],.005)
        return np.vstack((small[upper.cumsum()>r+3.],curve[last:]))
    masks={start['host']:trim(c),end['host']:trim(c[::-1,::-1])}
    tangent=[]
    for side,pts in ((start,c),(end,c[::-1,::-1])):
        axis=side['axis']
        direction=side['side']
        outward=direction*np.diff(pts[:1,:,axis],axis=1)
        straights=norm(np.diff(pts[:1],axis=1),axis=2)
        tangent.append(float(np.min(outward/straights)))
    for key,b,rho in obs:
        # Account for the extra radius only on the two face axes.
        rad=np.array([rho,0.,rho])
        rough=norm(np.maximum(0,np.maximum(lower-b[3:],b[:3]-upper)-rad))-r
        if rough>=min(5.,closest.get(key,5.)):
            continue
        use=c
        if key in masks:
            side=start if key==start['host'] else end
            j=side['axis']
            plane=b[j+3] if side['side']==1 else b[j]
            exit_point=c[0,0] if key==start['host'] else c[-1,3]
            # A coplanar piece of the same body can carry the wire mouth.
            # Check adjacent capacitors and case steps right to the endpoint.
            if abs(plane-exit_point[j]-(0 if key=='tabs' else side['side']))<1.e-6:
                use=masks[key]
        assert len(use)>0
        gap=support(use,b,rho)-r
        closest[key]=min(closest.get(key,5.),gap)
    return closest,min(tangent)
