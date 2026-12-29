"""Resolve signed heat flow across the solved cell faces. Report lateral transport and each foil gap."""
import numpy as np
from solid import conductance

PITCH=8.


def tiles(q,n):
    height,width=q.shape
    v=np.pad(q,[(0,(-height)%n),(0,(-width)%n)])
    return v.reshape(v.shape[0]//n,n,v.shape[1]//n,n).sum(axis=(1,3))


def flow(f):
    return dict(net_W=float(f.sum()),forward_W=float(f[f>0].sum()),reverse_W=float(-f[f<0].sum()))


def net_plane(u,gx,gy,gz):
    ax=gx*(u[:,:,:-1]-u[:,:,1:])
    ay=gy*(u[:,:-1,:]-u[:,1:,:])
    az=gz*(u[:-1]-u[1:])
    fresh=np.zeros_like(u)
    fresh[:,:,:-1]+=ax
    fresh[:,:,1:]-=ax
    fresh[:,:-1,:]+=ay
    fresh[:,1:,:]-=ay
    fresh[:-1]+=az
    fresh[1:]-=az
    return fresh,ax.sum(axis=0),ay.sum(axis=0),[flow(a) for a in az]


def reduce_grid(fx,fy,out,n):
    # Collect the east and south faces of each tile. The outer edges have no lateral conductor.
    east=tiles(np.pad(fx,[(0,0),(0,1)])[:,n-1::n].repeat(n,axis=1)/n,n) if fx.shape[1]+1>=n else None
    ny,nx=out.shape
    x=np.zeros((ny,nx))
    y=np.zeros((ny,nx))
    x[:,n-1:-1:n]=fx[:,n-1::n]
    y[n-1:-1:n,:]=fy[n-1::n,:]
    right,down=tiles(x,n),tiles(y,n)
    if east is not None:assert np.max(abs(east-right[:,:east.shape[1]]))<1.e-10
    left=np.roll(right,1,axis=1)
    up=np.roll(down,1,axis=0)
    assert np.max(abs(up[0,:]))==0 and np.max(abs(left[:,0]))==0
    # The two face sums and cell balance must give identical divergence on the coarse grid.
    divergence=right-left+down-up
    diff=float(np.max(abs(divergence-tiles(out,n))))
    assert diff<1.e-9 and abs(divergence.sum())<1.e-9,diff
    return (left+right)*.5,(up+down)*.5,divergence,right,down,diff


def per_board(b,t,reference,options):
    idx=b.index
    n=round(PITCH/b.h)
    assert n>0 and abs(n*b.h-PITCH)<1.e-9
    valid=idx>=0
    u=np.where(valid,t[idx],0.)
    gx,gy,gz=conductance(b.spec,options.foil,options.wall)
    gx*=valid[:,:,:-1]&valid[:,:,1:]
    gy*=valid[:,:-1,:]&valid[:,1:,:]
    gz*=valid[:-1]&valid[1:]
    heat,x,y,layers=net_plane(u,gx,gy,gz)
    delta=float(np.max(abs(heat[valid]-reference[idx[valid]])))
    assert delta<1.e-8,delta
    a,c,div,east,south,err=reduce_grid(x,y,heat.sum(axis=0),n)
    mag=np.hypot(a,c)
    keep=tiles(valid[0].astype(int),n)>0
    assert np.isfinite(mag).all() and np.all(mag[~keep]==0)
    rows=np.stack([a,c,div,east,south],axis=-1).reshape(-1,5)
    sample=np.round(rows,10)
    assert np.max(abs(rows-sample))<1.e-10
    return dict(tile_mm=PITCH,h=len(a),w=a.shape[1],rows=sample.tolist(),
        columns=['east_mean_W','south_mean_W','net_out_W','east_face_W','south_face_W'],
        peak_W=float(mag.max()),x_face_peak_W=float(abs(east).max()),y_face_peak_W=float(abs(south).max()),
        gap_to_next_foil=layers,cell_balance_error_W=delta,tile_balance_error_W=err)


def result(p,t):
    m=p.m
    net=m.net
    # The sparse matrix includes environmental and device paths. Remove these first for an independent audit.
    balance=m.base@t-(net.env+m.rad.diag)*t
    for i,j,g in net.cross.values():
        q=g*(t[i]-t[j])
        np.add.at(balance,i,-q)
        np.add.at(balance,j,q)
    assert np.max(abs(balance[net.solid_size:]))<1.e-8
    return {k:per_board(b,t,balance,m.options) for k,b in net.boards.items()}


def check():
    for height,width in ((32,53),(1,2),(18,32),(11,19),(7,5)):
        shape=(3,height,width)
        uniform=np.ones(shape)
        grid=uniform*np.arange(width)[None,None,::-1]
        gx=uniform[:,:,1:]
        gy=uniform[:,1:,:]
        gz=uniform[1:]
        for sign in (1,-1):
            heat,x,y,z=net_plane(sign*grid,gx,gy,gz)
            assert np.all(x==sign*len(gx)) and np.all(y==0.) and all(not a['net_W'] for a in z)
            for n in (1,2,4,8,16):
                a,c,div,east,south,diff=reduce_grid(x,y,heat.sum(axis=0),n)
                assert np.min(sign*a)>=0 and np.all(c==0.) and abs(div.sum())<1.e-10 and diff<1.e-10
                if width>n:
                    assert east[0,0]==sign*len(gx)*min(n,height) and sign*div[0,0]>0
        heat,x,y,z=net_plane(uniform*np.arange(3.)[:,None,None],gx,gy,gz)
        assert np.all(x==0.) and np.all(y==0.) and all(i['net_W']==-height*width for i in z)
    print('flow_vectors.py uniform gradient, reverse flow, partial tiles and foil order agree')


if __name__=='__main__':check()
