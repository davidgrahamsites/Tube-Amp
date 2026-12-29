"""Return a close viewpoint. Only the independent clearance reports supply distances."""
from scipy.spatial import cKDTree
import numpy as np
from numpy.linalg import norm

def focus(cables,pairs,bands):
    routes={}
    for r in cables:
        k=r['key']
        centers=r['c'][:,0]
        rad=np.zeros(len(centers))
        if k in bands:
            b=bands[k]
            x=np.r_[0.,r['hi'].cumsum()][:-1]
            for j in b['indices']:
                rad[np.abs(x-x[j])<=b['width_mm']*.5]=b['radial_mm']
        routes[k]=(cKDTree(centers),centers,rad,r['r'])
    out=[]
    for p in pairs:
        a,b=p['first'],p['second']
        _,u,w,r=routes[a]
        other,v,h,s=routes[b]
        area=other.query_ball_point(u,p['lower_mm']+r+s+2.0)
        i=np.repeat(np.arange(len(u)),[len(z)for z in area])
        j=np.concatenate(area).astype(int)
        assert len(i)
        closest=np.argmin(norm(u[i]-v[j],axis=1)-w[i]-h[j])
        aim=(u[i[closest]]+v[j[closest]])*.5
        out.append([a,b,round(p['lower_mm'],4),aim.round(3).tolist()])
    return out
