"""Solve an ideal closed tray with spreading and two resistive patches. Lengths in mm at the input."""
from itertools import product
import numpy as np
from scipy.sparse import coo_matrix,diags
from scipy.sparse.linalg import splu


class Sheet:
    def __init__(self,parts,pkg,step,patches=None,exposure=None):
        self.spec=parts
        self.pkg=pkg
        self.step=step
        dimensions=pkg['outer_xyz_mm']
        nx,ny,nz=counts=[round(z/step)for z in dimensions]
        assert [n*step for n in counts]==dimensions
        center=[]
        first={}
        neighbors=[]
        # One cell per exterior square. Connect exactly two cells at each shared edge.
        # A folded edge has the same two half-pitch paths as a flat edge.
        for fixed in range(3):
            a,b=[j for j in range(3) if j!=fixed]
            for f,i,j in product((0,counts[fixed]),range(counts[a]),range(counts[b])):
                def vertex(x,y):
                    p=[0]*3
                    p[fixed],p[a],p[b]=f,x,y
                    return tuple(p)
                corners=[vertex(i,j),vertex(i+1,j),vertex(i+1,j+1),vertex(i,j+1)]
                n=len(center)
                center.append(vertex(i+.5,j+.5))
                for left,right in zip(corners,corners[1:]+corners[:1],strict=True):
                    k=(min(left,right),max(left,right))
                    if k in first:neighbors.append((n,first.pop(k)))
                    else:first[k]=n
        assert not first and len(neighbors)==2*len(center)
        self.n=n=len(center)
        pts=np.asarray(center)*step
        self.air=np.r_[np.full(n,(step/1000)**2),0.,0.]
        assert abs(self.air.sum()-pkg['smooth_area_m2'])<1.e-10
        if exposure is not None:
            self.air[:n]*=exposure(pts)
            assert 0<self.air.sum()<=pkg['smooth_area_m2']+1.e-10 and self.air.min()>=0.
        self.x,self.y=np.array(neighbors).T.tolist()
        assert np.all(np.bincount(self.x+self.y)==4)
        self.g=[parts['metal_k_W_mK']*pkg['wall_mm']*.001]*len(self.x)
        # Normalize each contact independently. Rectangles must use width times height.
        self.weight=np.zeros((n,2))
        for j,key in enumerate(('SK624','SK426')):
            plate=pkg['centers'][key]
            if patches is None:
                width,height=plate['pad_mm']
                bands=[(plate['center_x_mm'],width,parts['plate_center_z_mm'],height)]
            else:bands=patches[key]
            rear=pts[:,1]==ny*step
            area=np.zeros(np.count_nonzero(rear))
            x,z=pts[rear,0],pts[rear,2]
            def overlap(vec,mid,size):
                length=np.minimum(vec+step/2,mid+size/2)-np.maximum(vec-step/2,mid-size/2)
                return length.clip(min=0.)
            for mid,w,cz,d in bands:
                area+=overlap(x,mid,w)*overlap(z,cz,d)
            assert area.max()<=step**2+1.e-9
            claim=sum(w*d for _,w,_,d in bands)
            assert abs(area.sum()-claim)<1.e-7
            self.weight[rear,j]=area/claim
        assert np.allclose(self.weight.sum(axis=0),1.,rtol=0,atol=1.e-12)
        assert not np.any(self.weight[:,0]*self.weight[:,1])

    def evaluate(self,h,extra=0.):
        assert h>0 and extra>=0
        j,t=np.nonzero(self.weight)
        c=np.array([self.pkg['centers'][k]['branch_K_W']+extra for k in ('SK624','SK426')])[t]
        gx=np.r_[self.x,j]
        gy=np.r_[self.y,self.n+t]
        g=np.r_[self.g,self.weight[j,t]/c]
        k=self.n+2
        mat=coo_matrix((np.r_[g,g,-g,-g],(np.r_[gx,gy,gx,gy],np.r_[gx,gy,gy,gx])),shape=(k,k)).tocsc()
        mat+=diags(h*self.air,format='csc')
        power=np.zeros((k,2))
        power[-2:]=np.eye(2)
        temperatures=splu(mat).solve(power)
        values=temperatures[-2:]
        residual=float(abs(mat@temperatures-power).max())
        balance=float(abs(h*self.air@temperatures-1).max())
        assert max(residual,balance)<1.e-8
        assert np.all(temperatures>0) and abs(values[0,1]-values[1,0])<1.e-9
        assert np.linalg.eigvalsh(values).min()>0
        return dict(cells=self.n,step_mm=self.step,h_W_m2K=h,extra_K_W=extra,
             pair_K_W=[float(values[0,0]),float(values[1,1]),float(values[1,0])],
             residual_W=residual,balance_W=balance,ideal_full_wall_K_W=1/(self.air.sum()*h))
