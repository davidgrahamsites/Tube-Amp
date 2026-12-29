"""Local four-layer steady conduction. No airflow, load, die or cabinet model."""
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import cg


def edges(a,b,pitch):
    # Keep the exact copper boundary even on the coarser mesh.
    return np.r_[np.linspace(0,a,round(a/pitch)+1),np.linspace(a,b,round((b-a)/pitch)+1)[1:]]


def rings(layer,x,y,ri,ro):
    # Count arcs on each cell and estimate the unplated bore area in that cell.
    xx,yy=np.meshgrid(x[:-1],y[:-1],indexing='ij')
    dx=np.diff(x)[:,None]
    dy=np.diff(y)[None,:]
    ring=np.zeros_like(xx)
    open_area=np.zeros_like(xx)
    dist=np.full_like(xx,np.inf)
    angles=2*np.pi*(np.arange(1024)+.5)/1024
    u=(np.arange(20)+.5)/20
    for a,b in layer['holes']:
        radius=np.hypot(xx+dx/2-a,yy+dy/2-b)
        dist=np.minimum(radius,dist)
        i=np.searchsorted(x,a+ro*np.cos(angles))-1
        j=np.searchsorted(y,b+ro*np.sin(angles))-1
        np.add.at(ring,(i,j),1/len(angles))
        for i,j in zip(*np.where(radius<ri+np.hypot(dx,dy)/2),strict=True):
            xs=(x[i]+dx[i,0]*u-a)**2
            ys=(y[j]+dy[0,j]*u-b)**2
            open_area[i,j]=np.mean(xs[:,None]+ys[None,:]<ri**2)
    assert abs(ring.sum()-len(layer['holes']))<1.e-9
    return dist,ring,1.-open_area


class Network:
    def __init__(self):
        self.i=[]
        self.j=[]
        self.g=[]

    def link(self,i,j,g):
        valid=(i>=0)&(j>=0)&(g>0)
        self.i.append(i[valid])
        self.j.append(j[valid])
        self.g.append(np.broadcast_to(g,valid.shape)[valid])

    def solve(self,ambient):
        i,j,g=map(np.concatenate,(self.i,self.j,self.g))
        n=len(ambient)
        a=sparse.coo_matrix((g,(i,j)),shape=(n,n)).tocsr()
        a=a+a.T
        mat=sparse.diags(ambient+np.asarray(a.sum(axis=1)).ravel(),format='csr')-a
        power=np.zeros(n)
        power[-1]=.25
        pre=sparse.diags(1.0/mat.diagonal(),format='csr')
        t,info=cg(mat,power,M=pre,atol=0.,rtol=1.e-10,maxiter=4000)
        assert info==0,info
        residual=np.max(np.abs(mat@t-power))
        error=abs(4*(ambient@t)-1)
        assert max(residual,error)<1.e-7 and t.min()>0 and t.max()==t[-1]
        return t,float(residual),float(error)


def response(plan,layer,c):
    ti=plan['ti']
    width,height=ti['extent']
    w,h=c['half_box']
    x=edges(width/2,w,c['pitch'])
    y=edges(height/2,h,c['pitch'])
    dx=np.diff(x)[:,None]
    dy=np.diff(y)[None,:]
    area=dx*dy
    top=(x[1:,None]<=width/2)&(y[None,1:]<=height/2)
    t=c['plating_um']*.001
    ro=ti['drill']/2+(t if c['drill_is_finished']else 0)
    ri=ro-t
    barrel=np.pi*(ro**2-ri**2)
    distance,ring,cu=rings(layer,x,y,ri,ro)
    assert not np.any((cu==0)&(ring>0))
    clear=layer['pad']/2+c['clearance']
    plane=(distance>clear)&c['power']
    top_fill=top*(np.ones_like(cu)if layer['cap']else cu)
    fills=[top_fill,cu,plane.astype(float),cu]
    mask=np.asarray(fills)>0.
    nodes=np.full(mask.shape,-1,dtype=np.int32)
    nodes[mask]=np.arange(np.count_nonzero(mask))
    n=np.count_nonzero(mask)
    network=Network()
    ambient=np.zeros(n+1)
    thickness=np.array(c['foil_um'])*.001
    gap=c['outer_gap']
    core=c['total']-thickness.sum()-2*gap
    assert core>0 and thickness[0]==thickness[3]
    k=c['cu_k']*.001
    kf=c['fr4_k']*.001
    for l,(ids,volume)in enumerate(zip(nodes,fills,strict=True)):
        kt=thickness[l]*k
        g1=kt*dy/((dx[:-1]+dx[1:])/2)*np.minimum(volume[1:],volume[:-1])
        g2=kt*dx/((dy[:,:-1]+dy[:,1:])/2)*np.minimum(volume[:,1:],volume[:,:-1])
        network.link(ids[1:],ids[:-1],g1)
        network.link(ids[:,1:],ids[:,:-1],g2)
        if l in (1,3):
            # Direct the outer two edges of each ground sheet to a fixed reference.
            assert np.all(ids[-1]>=0) and np.all(ids[:,-1]>=0)
            ambient[ids[-1]]+=2*kt*dy[0]/dx[-1,0]
            ambient[ids[:,-1]]+=2*kt*dx[:,0]/dy[0,-1]
    f,a,b,z=nodes
    g_fr4=kf*area*cu
    network.link(f,a,g_fr4/gap)
    network.link(a,b,g_fr4/core)
    network.link(b,z,g_fr4/gap)
    network.link(a,z,g_fr4*(~plane)/(core+gap+thickness[2]))
    # Barrel spans the copper midplanes, bypassing the isolated power layer.
    fa=gap+(thickness[0]+thickness[1])/2
    az=c['total']-thickness[0]-fa
    ga=k*barrel*ring/fa
    gz=k*barrel*ring/az
    network.link(f,a,ga)
    network.link(a,z,gz)
    ax,ay=np.asarray(ti['aperture'])/2
    aperture=np.clip(ax-x[:-1,None],0,dx)*np.clip(ay-y[None,:-1],0,dy)
    if c.get('center_only')or c.get('rim_only'):
        inner=np.clip(ax/np.sqrt(2)-x[:-1,None],0,dx)*np.clip(ay/np.sqrt(2)-y[None,:-1],0,dy)
        aperture=inner if c.get('center_only')else aperture-inner
    solder=aperture*top_fill*c['joint']*c['solder_k']/c['solder_um']
    network.link(f,np.full_like(f,n),solder)
    temperatures,residual,err=network.solve(ambient)
    tf,ta,tz=temperatures[f],temperatures[a],temperatures[z]
    qf=4*np.sum(ga*(tf-ta))
    qb=4*np.sum(gz*(ta-tz))
    conduct=4*ambient*temperatures
    sink=lambda ids:float(conduct[ids[ids>=0]].sum())
    assert abs(sink(a)+sink(z)-1)<1.e-8
    sample={}
    if c==plan['base']:
        # Save one quadrant only. Mirror it for the front copper drawing.
        nx,ny=round(width/(2*c['pitch'])),round(height/(2*c['pitch']))
        assert abs(x[nx]-width/2)<1.e-9 and abs(y[ny]-height/2)<1.e-9
        sample['front_quarter_K']=np.round(np.where(f>=0,tf,0.)[:nx,:ny],5).tolist()
    return dict(**sample,quarter_nodes=int(n+1),core_mm=float(core),inner_diameter_mm=2*ri,
        barrel_area_mm2=float(barrel),center_depths_mm=[float(fa),float(az)],
        single_via_K_W=[float(fa/(k*barrel)),float(az/(k*barrel))],
        local_K_W=float(temperatures[-1]),first_vias_W=float(qf),deep_vias_W=float(qb),
        in1_edge_W=sink(a),back_edge_W=sink(z),error_W=err,node_residual_W=residual)
