"""Solve four face-connected foil planes. Apply package heat only to the solder interfaces."""
import numpy as np
from scipy.sparse.linalg import cg,splu
from shapely import contains_xy,Point
import pyamg
import material as m
from material import solid
from dataclasses import dataclass

AIR={'open':(25.,10.,10.),'restricted':(50.,3.,2.)}


def terminals(board,grid):
    # Use the actual wettable opening on U2.33. Exclude its copper extensions and the lead ends.
    out={}
    exposed,=[p.geom for p in board.pads() if p.ref=='U2'and not p.number]
    assert abs(exposed.area-4.11*4.36)<.00001
    for part in board.footprints:
        if part.ref.startswith('H'):continue
        nodes=[]
        weights=[]
        for pad in part.pads:
            if not pad.number or (part.ref=='U2' and pad.number!='33'):continue
            geom=exposed if part.ref=='U2'else pad.geom
            if pad.drill:geom=geom.difference(Point(pad.x,pad.y).buffer(pad.drill/2))
            x0,y0,x1,y1=geom.bounds
            x,y=np.meshgrid(np.arange(x0+.0125,x1,.025),np.arange(y0+.0125,y1,.025))
            ok=contains_xy(geom,x,y)
            assert ok.any()
            ix,counts=np.unique(grid.index_at(0,x[ok]-90,y[ok]-65),return_counts=True)
            nodes.extend(ix.tolist())
            weights.extend((counts*geom.area/np.sum(counts)).tolist())
        assert len(nodes)>0
        out[part.ref]=np.asarray(nodes),np.array(weights)/sum(weights)
    assert len(out)==55
    return out


def bins(grid,rows):
    q=rows
    x,y=q[:,2],q[:,3]
    layer=q[:,1].astype(int)
    # Split each barrel segment at its two end faces. Track tiles use a uniform 0.5 mm source.
    barrel=q[:,0]==1
    n=2 if grid.h<.5 else 1
    out=np.zeros(grid.index.max()+1)
    for k in (0,1):
        p=grid.index_at(layer[barrel]+k,x[barrel],y[barrel])
        np.add.at(out,p,q[barrel,4]/2)
    u=(np.arange(n)+.5)*.5/n-.25
    for dx in u:
        for dy in u:
            p=grid.index_at(layer[~barrel],x[~barrel]+dx,y[~barrel]+dy)
            np.add.at(out,p,q[~barrel,4]/n**2)
    assert abs(out.sum()-sum(q[:,4]))<1.e-11
    return out


class Plate(solid.Network):
    def __init__(self,spec,env,parts=None):
        self.grid=solid.Grid.create('T05',spec,0)
        self.boards={'T05':self.grid}
        self.size=int(self.grid.index.max())+1
        self.env=np.zeros(self.size)
        self.side={}
        self.series=[]
        self.cross={}
        self.air,self.front,self.back=AIR[env]
        self.wire()
        for label,k,h in [('front',0,self.front),('back',3,self.back)]:
            self.sink(self.grid.index[k],h*spec['fill']*self.grid.h**2*1.e-6,label)
        self.a=self.assemble()
        self.parts=parts
        # Direct factorization for coarse and intermediate sweeps only.
        if self.grid.h>=1.:
            self.direct=splu(self.a.tocsc(),permc_spec='MMD_AT_PLUS_A',diag_pivot_thresh=0.)
        else:
            self.direct=None
            np.random.seed(5062)
            self.ml=pyamg.ruge_stuben_solver(self.a,strength=('classical',{'theta':.2}),max_levels=19,max_coarse=96)
            self.pre=self.ml.aspreconditioner()

    def inputs(self,w,tiles):
        f=bins(self.grid,tiles)
        for key,value in w['parts_W'].items():
            if not value:continue
            i,p=self.parts[key]
            np.add.at(f,i,p*value)
        assert abs(f.sum()-w['total_board_W'])<1.e-9
        return f

    def calculate(self,f,seed=None):
        if self.direct is not None:x=self.direct.solve(f)
        else:
            x,code=cg(self.a,f,x0=seed,M=self.pre,rtol=3.e-10,atol=1.e-14,maxiter=350)
            assert code==0,code
        residual=float(np.max(np.abs(self.a@x-f)))
        total=float(f.sum())
        err=float(np.dot(self.env,x)-total)
        assert residual<1.e-8 and abs(err)<1.e-7 and min(x)>0,(residual,err,min(x))
        a=self.air
        face,_=self.budget(x)
        peak={}
        for ref in ['U2','U1','L1','L2','C17','C18','C21','C24']:
            j,p=self.parts[ref]
            peak[ref]=dict(mean_C=float(a+x[j]@p),peak_C=float(a+np.max(x[j])))
        k,i,j=np.argwhere(self.grid.index==np.argmax(x))[0].tolist()
        # Count net vertical energy through each interlayer boundary in the same units as the solve.
        planes=np.array([self.grid.cells(x,i)for i in range(4)])
        gz=solid.conductance(self.grid.spec)[2]
        transfer=gz*(planes[:-1]-planes[1:])
        zflow=[dict(net_W=float(np.nansum(d)),down_W=float(np.nansum(np.maximum(d,0))),
            up_W=float(-np.nansum(np.minimum(d,0))))for d in transfer]
        for k0,entry in enumerate(zflow):
            supplied=f[self.grid.index[:k0+1][self.grid.index[:k0+1]>=0]].sum()
            assert abs(entry['net_W']-supplied+face['front'])<1.e-7
        result=dict(max_C=float(x.max()+a),peak_local_mm=[(j+.5)*self.grid.h,(i+.5)*self.grid.h],
            layer=k,minimum_C=float(x.min()+a),faces_W=face,through=zflow,total_W=total,
            hole_and_sheet_error_W=err,max_residual_W=residual,terminals=peak)
        return result,x,planes+a,transfer


if __name__=='__main__':
    import sys
    from pathlib import Path
    import heat_load as h
    work=Path(sys.argv[1])
    reader=h.lm.Reader(work,False)
    doc=next(h.sweep(work,reader,['choke:1']))
    tiles=doc.tiles(reader)
    b,_,_=m.c.build(False)
    for size in (1.,.5,.25):
        q=m.load(work,False,size)
        grid=solid.Grid.create('T05',q,0)
        parts=terminals(b,grid)
        model=Plate(q,'open',parts)
        data=model.calculate(model.inputs(doc.detail,tiles))[0]
        print('plate.py',size,doc.name,data['total_W'],data['max_C'],data['faces_W'],flush=True)
        del model
