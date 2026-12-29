"""Balance heat across eight separate copper depths. Preserve both external cooling boundaries."""
import sys,json
from pathlib import Path
from collections import defaultdict
import numpy as np
from shapely import Point,union_all,contains_xy
from scipy.sparse.linalg import cg
import pyamg
from sources import W,L,HERE,E,PCB,ID,sha,read,write,OFF
import stack_case as core
from stack_case import solid
import foil_case as foil

AIR={'open':(25.,10.,10.),'restricted':(50.,3.,2.)}
OUT=E/'heat.json'


def regions(grid,board):
    # Intersect the actual copper land regions with the cell map.
    # Both ends of a plated through-hole share the placement weight.
    points={}
    for part in board.footprints:
        if part.ref.startswith('H'):continue
        faces=defaultdict(list)
        for pad in part.pads:
            if part.ref=='U2':
                if pad.number:continue
                assert abs(pad.geom.area-4.11*4.36)<1.e-5
                faces[0].append(pad.geom)
                continue
            if not pad.number:continue
            shape=pad.geom
            if pad.drill:
                shape=shape.difference(Point(pad.x,pad.y).buffer(pad.drill/2))
            for layer,side in ((0,'F.Cu'),(7,'B.Cu')):
                if side in pad.layers:faces[layer].append(shape)
        nodes=[]
        weights=[]
        for k,lands in faces.items():
            area=union_all(lands)
            x,y,a,b=area.bounds
            u,v=np.meshgrid(np.arange(x+.0125,a,.025),np.arange(y+.0125,b,.025))
            inside=contains_xy(area,u,v)
            assert inside.any()
            ix,w=np.unique(grid.index_at(k,u[inside]-90,v[inside]-65),return_counts=True)
            nodes.extend(ix)
            weights.extend(w)
        assert nodes,part.ref
        points[part.ref]=(np.array(nodes,dtype=int),np.asarray(weights,dtype=float)/sum(weights))
    assert len(points)==284
    return points


def apply(grid,parts,tiles,total,q):
    # The source ledger already includes a copper allowance in its drive estimate.
    # Move that energy from the bridge reserve to the actual loss tiles once.
    power=q['parts_W'].copy()
    power['U2']-=float(tiles.sum())
    assert power['U2']>0
    f=np.zeros(total)
    assert tiles.shape==grid.index.shape
    k,y,x=np.where(tiles>0)
    ids=grid.index_at(k,core.H*(x+.5),core.H*(y+.5))
    np.add.at(f,ids,tiles[k,y,x])
    for r,w in power.items():
        loc,weight=parts[r]
        np.add.at(f,loc,w*weight)
    assert abs(f.sum()+q['transfer_W']-q['source_W'])<1.e-9
    return f,power


class Field(solid.Network):
    def __init__(self,grid,mode):
        self.grid=grid
        self.boards={'T05':grid}
        self.size=int(grid.index.max())+1
        self.env=np.zeros(self.size)
        self.side={}
        self.series=[]
        self.cross={}
        self.air,self.top,self.back=AIR[mode]
        self.wire()
        for name,k,h in [('front',0,self.top),('rear',7,self.back)]:
            self.sink(grid.index[k],h*grid.spec['fill']*grid.h**2*1.e-6,name)
        self.a=self.assemble()

    def calculate(self,source,parts):
        np.random.seed(2056)
        ml=pyamg.ruge_stuben_solver(self.a,strength=('classical',{'theta':.2}),max_levels=19,max_coarse=96)
        x,exit_code=cg(self.a,source,M=ml.aspreconditioner(),rtol=3.e-10,atol=1.e-14,maxiter=420)
        assert exit_code==0
        face,_=self.budget(x)
        mismatch=float(sum(face.values())-source.sum())
        residual=float(np.max(np.abs(self.a@x-source)))
        assert residual<1.e-8 and abs(mismatch)<1.e-7 and min(x)>0
        temp=np.stack([self.grid.cells(self.air+x,k)for k in range(8)])
        gx,gy,gz=solid.conductance(self.grid.spec)
        east=np.nan_to_num(gx*(temp[:,:,:-1]-temp[:,:,1:]))
        down=np.nan_to_num(gy*(temp[:,:-1]-temp[:,1:]))
        zflow=np.nan_to_num(gz*(temp[:-1]-temp[1:]))
        depth=[]
        for k,flows in enumerate(zflow):
            plane=self.grid.index[:k+1]
            input_W=float(source[plane[plane>=0]].sum())
            error=float(flows.sum()-input_W+face['front'])
            assert abs(error)<1.e-7
            depth.append(dict(net_W=float(flows.sum()),down_W=float(np.maximum(flows,0).sum()),
                        up_W=float(-np.minimum(flows,0).sum()),error_W=error))
        peaks=[]
        for z in temp:
            iy,ix=np.unravel_index(np.nanargmax(z),z.shape)
            peaks.append(dict(peak_C=float(z[iy,ix]),xy_mm=[(ix+.5)*core.H,(iy+.5)*core.H],
                       mean_C=float(np.nanmean(z))))
        lands={r:dict(peak_C=float(self.air+np.max(x[i])),mean_C=float(self.air+x[i]@w))
            for r,(i,w)in sorted(parts.items())}
        record=dict(air_C=self.air,front_h=self.top,rear_h=self.back,removed_W=face,
            input_W=float(source.sum()),balance_error_W=mismatch,max_cell_error_W=residual,
            between_layers=depth,layers=peaks,lands=lands)
        return record,dict(temp_C=temp,east_W=east,south_W=down,through_W=zflow)


def keys():
    return {str(p.relative_to(W)):sha(p)for p in (E/'sources.json',core.OUT,foil.OUT,
        Path(core.__file__),Path(foil.__file__),Path(__file__),Path(solid.__file__),PCB,ID)}


def run(work,check):
    board=core.physical()
    tile=foil.solve(work,True)
    spec=core.load(work)
    grid=solid.Grid.create('T05',spec,0)
    parts=regions(grid,board)
    q=read(E/'sources.json')
    f,devices=apply(grid,parts,tile,int(grid.index.max())+1,q)
    data=dict(inputs=keys(),step_mm=core.H,power_W=devices,copper_W=float(tile.sum()),
        total_W=float(f.sum()),mode={},**OFF)
    for mode in AIR:
        file=work/'carrier-g'/('plate-'+mode+'.npz')
        if not check:
            r,fields=Field(grid,mode).calculate(f,parts)
            np.savez_compressed(file,**fields)
            r['fields_hash']=sha(file)
        else:
            ref=read(OUT)
            r=ref['mode'][mode]
            assert r['fields_hash']==sha(file)
            with np.load(file,allow_pickle=False)as item:
                fields={k:item[k]for k in item.files}
        audit(fields,grid,mode,r,f,parts)
        data['mode'][mode]=r
        print('plate_case.py',mode,r['removed_W'],r['balance_error_W'],[p['peak_C']for p in r['layers']],flush=True)
    write(OUT,data,check)


def audit(fields,grid,mode,r,source,parts):
    a,front,rear=AIR[mode]
    t=fields['temp_C']
    assert np.array_equal(np.isnan(t),grid.index<0)
    assert t.shape==(8,128,216)
    out=np.zeros_like(t)
    for direction,axis in [('east_W',2),('south_W',1),('through_W',0)]:
        q=fields[direction]
        assert np.isfinite(q).all()
        pads=[(0,0)]*3
        pads[axis]=(1,1)
        out+=np.diff(np.pad(q,pads),axis=axis)
    for name,k,h in [('front',0,front),('rear',-1,rear)]:
        heat=np.nan_to_num(t[k]-a)*grid.spec['fill']*grid.h**2*1.e-6*h
        assert abs(heat.sum()-r['removed_W'][name])<1.e-9
        out[k]+=heat
    active=grid.index>=0
    assert np.max(np.abs(out[active]-source[grid.index[active]]))<1.e-8
    by_id=t[active]
    for ref,(nodes,weight)in parts.items():
        assert abs(by_id[nodes]@weight-r['lands'][ref]['mean_C'])<1.e-7
        assert abs(max(by_id[nodes])-r['lands'][ref]['peak_C'])<1.e-7
    assert abs(r['input_W']-sum(r['removed_W'].values()))<1.e-7


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]).resolve(),'--check'in sys.argv)
